#!/usr/bin/env python3
# DEATH (visual only): when survival.health() <= 0 the player's avatar falls over on its side
# (Minecraft: flip = sqrt((ticks - 1) / 20 * 1.6), at most 1, times 90 degrees) and stays red.
# It does NOT respawn or stop the player: the game has no death handling in main.cpp.
# You only see it in third person.
# Run from the project root (after apply_bow.py):
#   python3 apply_death_visual.py
# Backups: <file>.bak_death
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
    target = path + ".bak_death"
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
        print("       (run the earlier patches first, the last one is apply_bow.py)")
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
     "    void setBowDrawn(bool value) {\n        bowDrawn = value;\n    }\n",
     "    void setBowDrawn(bool value) {\n        bowDrawn = value;\n    }\n"
     "    // DEATH: the body falls over while dead (call every frame).\n"
     "    void setDead(bool value) {\n        dead = value;\n    }\n"),
    ("hpp members",
     "    bool bowDrawn{false}; // BOW\n    float bowBlend{0.0f};\n",
     "    bool bowDrawn{false}; // BOW\n    float bowBlend{0.0f};\n"
     "    bool dead{false}; // DEATH\n    float deathTime{0.0f};\n"),
]

CPP_EDITS = [
    ("cpp clear",
     "    bowBlend = 0.0f;\n}\n",
     "    bowBlend = 0.0f;\n    deathTime = 0.0f;\n}\n"),
    ("cpp update",
     "        rollAngles[3] *= 1.0f - bowBlend;\n    }\n}\n",
     "        rollAngles[3] *= 1.0f - bowBlend;\n    }\n"
     "\n"
     "    // ---- DEATH: seconds since the player died (0 while alive) ----\n"
     "    deathTime = dead ? deathTime + dt : 0.0f;\n"
     "}\n"),
    ("cpp draw",
     "    model->draw(program, feetPosition, 90.0f - bodyYaw, angles.data(), angles.size(), "
     "hurtTime > 0.0f ? 1.0f : 0.0f,\n"
     "                0.0f, yawAngles.data(),",
     "    // DEATH (LivingEntityRenderer): the body flips sqrt((ticks - 1) / 20 * 1.6) of 90 degrees,\n"
     "    // at most all of it, and stays red. The body is raised a little so it lies on the ground.\n"
     "    const float deathTicks = deathTime * 20.0f;\n"
     "    const float flip =\n"
     "        deathTime > 0.0f\n"
     "            ? std::min(1.0f, std::sqrt(std::max(0.0f, (deathTicks - 1.0f) / 20.0f * 1.6f)))\n"
     "            : 0.0f;\n"
     "    const Vec3 drawFeet{feetPosition.x, feetPosition.y + 0.1f * flip, feetPosition.z};\n"
     "    model->draw(program, drawFeet, 90.0f - bodyYaw, angles.data(), angles.size(),\n"
     "                (hurtTime > 0.0f || deathTime > 0.0f) ? 1.0f : 0.0f,\n"
     "                90.0f * flip, yawAngles.data(),"),
]

DEAD_LINE = "                playerAvatar.setDead(survival.health() <= 0.0f); // DEATH\n"


def patch_main(path):
    text = read(path)
    if "playerAvatar.setDead(" in text:
        print("already patched:", path)
        return
    needle = "playerAvatar.setSneaking("
    if text.count(needle) != 1:
        print("ERROR: could not find the playerAvatar.setSneaking(...) call in main.cpp exactly once.")
        sys.exit(1)
    index = text.index(needle)
    line_start = text.rfind("\n", 0, index) + 1
    backup(path)
    write(path, text[:line_start] + DEAD_LINE + text[line_start:])
    print("patched", path)


def main():
    avatar_hpp = pick("PlayerAvatar.hpp", "setBowDrawn")
    avatar_cpp = pick("PlayerAvatar.cpp", "bowBlend")
    main_cpp = pick("main.cpp", "playerAvatar.setSneaking(")
    patch(avatar_hpp, HPP_EDITS, "setDead")
    patch(avatar_cpp, CPP_EDITS, "deathTime")
    patch_main(main_cpp)
    print("\nDone. Rebuild. At health 0 the avatar falls over (look at it in third person).")


if __name__ == "__main__":
    main()
