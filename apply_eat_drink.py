#!/usr/bin/env python3
# EAT_DRINK: third-person eating / drinking animation for the player's avatar.
#   - eating : the right arm is raised to the mouth and bobs (chewing)
#   - drinking: the arm is held up to the mouth and the head tilts back a little
# (Vanilla Minecraft has no special third-person pose for this; it is a custom animation.)
# Run from the project root (after apply_sneak.py / apply_sneak_sprint.py):
#   python3 apply_eat_drink.py
# Backups: <file>.bak_eat_drink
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
    target = path + ".bak_eat_drink"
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
        print("       (run the earlier patches first: apply_player_anim, apply_hurt_fix, apply_sneak)")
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
    ("hpp method",
     "    // SNEAK: crouch pose (call every frame).\n"
     "    void setSneaking(bool value) {\n        sneaking = value;\n    }\n",
     "    // SNEAK: crouch pose (call every frame).\n"
     "    void setSneaking(bool value) {\n        sneaking = value;\n    }\n"
     "    // EAT_DRINK: right arm to the mouth while eating / drinking (call every frame).\n"
     "    void setUsing(bool eatingNow, bool drinkingNow) {\n"
     "        eating = eatingNow;\n        drinking = drinkingNow;\n    }\n"),
    ("hpp members",
     "    bool sneaking{false};\n    float sneakBlend{0.0f};\n",
     "    bool sneaking{false};\n    float sneakBlend{0.0f};\n"
     "    bool eating{false}; // EAT_DRINK\n    bool drinking{false};\n"
     "    float eatBlend{0.0f};\n    float drinkBlend{0.0f};\n    float chewPhase{0.0f};\n"),
]

CPP_EDITS = [
    ("cpp clear",
     "    hurtTime = 0.0f;\n    sneakBlend = 0.0f;\n}\n",
     "    hurtTime = 0.0f;\n    sneakBlend = 0.0f;\n"
     "    eatBlend = 0.0f;\n    drinkBlend = 0.0f;\n}\n"),
    ("cpp update",
     "    angles[5] += (-88.0f - angles[5]) * sit;\n}\n",
     "    angles[5] += (-88.0f - angles[5]) * sit;\n"
     "\n"
     "    // ---- EAT_DRINK: raise the right arm to the mouth (custom, not vanilla) ----\n"
     "    // Negative pitch = forward/up. Eating bobs the hand (chewing, about 5 times a second);\n"
     "    // drinking holds it higher and tips the head back a little.\n"
     "    const float useRate = std::min(1.0f, dt * 12.0f);\n"
     "    eatBlend += ((eating && !swimming ? 1.0f : 0.0f) - eatBlend) * useRate;\n"
     "    drinkBlend += ((drinking && !swimming ? 1.0f : 0.0f) - drinkBlend) * useRate;\n"
     "    chewPhase += dt * 31.0f;\n"
     "    const float useBlend = std::max(eatBlend, drinkBlend);\n"
     "    if (useBlend > 0.001f) {\n"
     "        const float eatArm = -92.0f + std::sin(chewPhase) * 4.0f;\n"
     "        const float drinkArm = -108.0f;\n"
     "        angles[2] += (eatArm - angles[2]) * eatBlend;\n"
     "        angles[2] += (drinkArm - angles[2]) * drinkBlend;\n"
     "        angles[0] -= 12.0f * drinkBlend;\n"
     "        yawAngles[2] += 28.0f * useBlend; // engine +yaw turns the right arm toward the face\n"
     "        rollAngles[2] *= 1.0f - useBlend;\n"
     "    }\n"
     "}\n"),
]

USING_LINE = ("                playerAvatar.setUsing(eatTimer >= 0.0f, drinkTimer >= 0.0f); "
              "// EAT_DRINK\n")


def patch_main(path):
    text = read(path)
    if "playerAvatar.setUsing(" in text:
        print("already patched:", path)
        return
    needle = "playerAvatar.setSneaking("
    if text.count(needle) != 1:
        print("ERROR: could not find the playerAvatar.setSneaking(...) call in main.cpp exactly once.")
        sys.exit(1)
    index = text.index(needle)
    line_start = text.rfind("\n", 0, index) + 1
    backup(path)
    write(path, text[:line_start] + USING_LINE + text[line_start:])
    print("patched", path)


def main():
    avatar_hpp = pick("PlayerAvatar.hpp", "setSneaking")
    avatar_cpp = pick("PlayerAvatar.cpp", "sneakBlend")
    main_cpp = pick("main.cpp", "playerAvatar.setSneaking(")
    patch(avatar_hpp, HPP_EDITS, "setUsing")
    patch(avatar_cpp, CPP_EDITS, "chewPhase")
    patch_main(main_cpp)
    print("\nDone. Rebuild, eat or drink something and look at yourself in third person.")


if __name__ == "__main__":
    main()
