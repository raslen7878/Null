#!/usr/bin/env python3
# SNEAK_HITBOX: the player's hitbox is 1.5 blocks high while sneaking (1.8 standing), like
# Minecraft. Standing up needs room: under a low ceiling the player stays crouched.
# Run from the project root (after apply_sneak_sprint.py):
#   python3 apply_sneak_hitbox.py
# Backups: <file>.bak_sneak_hitbox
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
    target = path + ".bak_sneak_hitbox"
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
        print("       (run apply_sneak_sprint.py first)")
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


HPP_EDITS = [
    ("hpp public",
     "    void releaseSneak() {\n        sneakingFlag = false;\n    }\n",
     "    void releaseSneak() {\n        sneakingFlag = false;\n    }\n"
     "    // SNEAK_HITBOX: 1.8 standing, 1.5 sneaking.\n"
     "    float hitboxHeight() const {\n        return bodyHeight;\n    }\n"),
    ("hpp private",
     "    bool hitWallLastFrame{false};\n",
     "    bool hitWallLastFrame{false};\n    float bodyHeight{Height}; // SNEAK_HITBOX\n"),
]

SNEAK_OLD = (
    "    sneakingFlag =\n"
    "        glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && !inFluid && !isSeated();\n"
)
SNEAK_NEW = (
    "    const bool shiftSneak =\n"
    "        glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && !inFluid && !isSeated();\n"
    "    // SNEAK_HITBOX: standing up needs room. Under a low ceiling the player stays crouched.\n"
    "    bool forcedCrouch = false;\n"
    "    if (!shiftSneak && bodyHeight < Height - 0.001f) {\n"
    "        const float crouchedHeight = bodyHeight;\n"
    "        bodyHeight = Height;\n"
    "        forcedCrouch = collidesAt(world, feetPosition, false);\n"
    "        bodyHeight = crouchedHeight;\n"
    "    }\n"
    "    sneakingFlag = shiftSneak || forcedCrouch;\n"
    "    bodyHeight = sneakingFlag ? SneakHeight : Height;\n"
)

CPP_EDITS = [
    ("constant",
     "constexpr float SneakStepDown = 0.6f;  // ground must be within this far below when sneaking\n",
     "constexpr float SneakStepDown = 0.6f;  // ground must be within this far below when sneaking\n"
     "constexpr float SneakHeight = 1.5f;    // SNEAK_HITBOX\n"),
    ("flying",
     "        sneakingFlag = false; // SNEAK_SPRINT\n        sprintingFlag = false;\n",
     "        sneakingFlag = false; // SNEAK_SPRINT\n        sprintingFlag = false;\n"
     "        bodyHeight = Height;\n"),
    ("sneak flag", SNEAK_OLD, SNEAK_NEW),
    ("edge guard",
     "    if (sneakingFlag && grounded) {\n        // SNEAK_EDGE",
     "    if (shiftSneak && grounded) {\n        // SNEAK_EDGE"),
    ("intersectsBlock",
     "           feetPosition.y + Height > static_cast<float>(blockY) + CollisionEpsilon &&\n",
     "           feetPosition.y + bodyHeight > static_cast<float>(blockY) + CollisionEpsilon &&\n"),
    ("collidesAt maxY",
     "    const int maxY = static_cast<int>(std::floor(feet.y + Height - CollisionEpsilon));\n",
     "    const int maxY = static_cast<int>(std::floor(feet.y + bodyHeight - CollisionEpsilon));\n"),
    ("collidesAt extras",
     "    if (withPointed && (touchesPointedDripstone(world, feet, halfWidth, Height) ||\n"
     "                        touchesDoorBoard(world, feet, halfWidth, Height))) {\n",
     "    if (withPointed && (touchesPointedDripstone(world, feet, halfWidth, bodyHeight) ||\n"
     "                        touchesDoorBoard(world, feet, halfWidth, bodyHeight))) {\n"),
    ("moveAxis inside",
     "    const bool insideBox = touchesPointedDripstone(world, feetPosition, halfWidth, Height) ||\n"
     "                           touchesDoorBoard(world, feetPosition, halfWidth, Height);\n",
     "    const bool insideBox = touchesPointedDripstone(world, feetPosition, halfWidth, bodyHeight) ||\n"
     "                           touchesDoorBoard(world, feetPosition, halfWidth, bodyHeight);\n"),
    ("moveAxis resting",
     "                verticalRestingY(world, candidate, step < 0.0f, withPointed, halfWidth, Height);\n",
     "                verticalRestingY(world, candidate, step < 0.0f, withPointed, halfWidth, bodyHeight);\n"),
]


def main():
    player_cpp = pick("Player.cpp", "sneakingFlag")
    player_hpp = pick("Player.hpp", "sneakingFlag")
    patch(player_hpp, HPP_EDITS, "bodyHeight")
    patch(player_cpp, CPP_EDITS, "bodyHeight")
    print("\nDone. Rebuild. Sneaking now makes the hitbox 1.5 blocks high; main.cpp is unchanged.")


if __name__ == "__main__":
    main()
