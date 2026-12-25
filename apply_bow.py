#!/usr/bin/env python3
# BOW: third-person bow-drawing pose for the player's avatar (vanilla BOW_AND_ARROW, right-handed):
#   both arms point where you look (pitch = -90 + head pitch), the bow arm turns slightly left,
#   the string arm turns in toward the face. Driven by main.cpp's bowHandFrame (0 = not drawing).
# Run from the project root (after apply_eat_drink.py):
#   python3 apply_bow.py
# Backups: <file>.bak_bow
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
    target = path + ".bak_bow"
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
        print("       (run the earlier patches first, the last one is apply_eat_drink.py)")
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
     "    void setUsing(bool eatingNow, bool drinkingNow) {\n"
     "        eating = eatingNow;\n        drinking = drinkingNow;\n    }\n",
     "    void setUsing(bool eatingNow, bool drinkingNow) {\n"
     "        eating = eatingNow;\n        drinking = drinkingNow;\n    }\n"
     "    // BOW: aiming pose while the bow is drawn (call every frame).\n"
     "    void setBowDrawn(bool value) {\n        bowDrawn = value;\n    }\n"),
    ("hpp members",
     "    float eatBlend{0.0f};\n    float drinkBlend{0.0f};\n    float chewPhase{0.0f};\n",
     "    float eatBlend{0.0f};\n    float drinkBlend{0.0f};\n    float chewPhase{0.0f};\n"
     "    bool bowDrawn{false}; // BOW\n    float bowBlend{0.0f};\n"),
]

CPP_EDITS = [
    ("cpp clear",
     "    eatBlend = 0.0f;\n    drinkBlend = 0.0f;\n}\n",
     "    eatBlend = 0.0f;\n    drinkBlend = 0.0f;\n    bowBlend = 0.0f;\n}\n"),
    ("cpp update",
     "        rollAngles[2] *= 1.0f - useBlend;\n    }\n}\n",
     "        rollAngles[2] *= 1.0f - useBlend;\n    }\n"
     "\n"
     "    // ---- BOW (HumanoidModel BOW_AND_ARROW, right-handed) ----\n"
     "    // Minecraft: both arms xRot = -pi/2 + head.xRot; right arm yRot = -0.1 + head.yRot,\n"
     "    // left arm yRot = 0.1 + head.yRot + 0.4. Engine yaw = -(Minecraft yRot), so the right arm\n"
     "    // turns +5.7 degrees and the left arm -28.6 degrees, both on top of the head's own yaw.\n"
     "    bowBlend += ((bowDrawn && !swimming ? 1.0f : 0.0f) - bowBlend) * std::min(1.0f, dt * 15.0f);\n"
     "    if (bowBlend > 0.001f) {\n"
     "        const float aim = -90.0f - pitch; // -90 + head pitch (looking down = positive)\n"
     "        const float headYaw = yawAngles[0];\n"
     "        angles[2] += (aim - angles[2]) * bowBlend;\n"
     "        angles[3] += (aim - angles[3]) * bowBlend;\n"
     "        yawAngles[2] += (5.73f + headYaw - yawAngles[2]) * bowBlend;\n"
     "        yawAngles[3] += (-28.65f + headYaw - yawAngles[3]) * bowBlend;\n"
     "        rollAngles[2] *= 1.0f - bowBlend;\n"
     "        rollAngles[3] *= 1.0f - bowBlend;\n"
     "    }\n"
     "}\n"),
]

BOW_LINE = "                playerAvatar.setBowDrawn(bowHandFrame != 0); // BOW\n"


def patch_main(path):
    text = read(path)
    if "playerAvatar.setBowDrawn(" in text:
        print("already patched:", path)
        return
    needle = "playerAvatar.setSneaking("
    if text.count(needle) != 1:
        print("ERROR: could not find the playerAvatar.setSneaking(...) call in main.cpp exactly once.")
        sys.exit(1)
    index = text.index(needle)
    line_start = text.rfind("\n", 0, index) + 1
    backup(path)
    write(path, text[:line_start] + BOW_LINE + text[line_start:])
    print("patched", path)


def main():
    avatar_hpp = pick("PlayerAvatar.hpp", "setUsing")
    avatar_cpp = pick("PlayerAvatar.cpp", "chewPhase")
    main_cpp = pick("main.cpp", "playerAvatar.setSneaking(")
    patch(avatar_hpp, HPP_EDITS, "setBowDrawn")
    patch(avatar_cpp, CPP_EDITS, "bowBlend")
    patch_main(main_cpp)
    print("\nDone. Rebuild, hold right mouse with a bow and arrows, and look at yourself in third person.")


if __name__ == "__main__":
    main()
