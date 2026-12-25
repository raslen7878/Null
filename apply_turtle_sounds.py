#!/usr/bin/env python3
"""apply_turtle_sounds.py  (TURTLE, part 2)

Run AFTER apply_turtle.py, from the project root:
    python3 apply_turtle_sounds.py

Adds the turtle sounds of the sub folders:
  swim/   swim1-5          -> TurtleSwim (now and then while it swims)
  baby/   hurt1-2, death1-2, shamble1-4 -> TurtleBabyHurt / TurtleBabyDeath / TurtleBabyWalk
(the baby/egg_hatched* and egg/* sounds are kept for the eggs, a later step).

Every changed file first gets a copy named <file>.before_turtle2. Nothing is written unless
ALL the anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()

TURTLE_CPP = "src/entities/mobs/passive/turtle/Turtle.cpp"
TURTLE_HPP = "src/entities/mobs/passive/turtle/Turtle.hpp"

PATCHES = [
    ("src/MobSound.hpp",
     "    TurtleWalk,",
     "    TurtleWalk,\n"
     "    TurtleSwim,\n"
     "    TurtleBabyHurt,\n"
     "    TurtleBabyDeath,\n"
     "    TurtleBabyWalk,"),

    ("src/SoundManager.cpp",
     "    case MobSound::TurtleWalk: return 0.5f;",
     "    case MobSound::TurtleWalk: return 0.5f;\n"
     "    case MobSound::TurtleSwim: return 0.4f;\n"
     "    case MobSound::TurtleBabyHurt: return 0.9f;\n"
     "    case MobSound::TurtleBabyDeath: return 0.9f;\n"
     "    case MobSound::TurtleBabyWalk: return 0.4f;"),

    ("src/SoundManager.cpp",
     '        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},',
     '        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},\n'
     '        {MobSound::TurtleSwim, "entities/turtle/swim", numberedNames("swim", 5)},\n'
     '        {MobSound::TurtleBabyHurt, "entities/turtle/baby", numberedNames("hurt", 2)},\n'
     '        {MobSound::TurtleBabyDeath, "entities/turtle/baby", numberedNames("death", 2)},\n'
     '        {MobSound::TurtleBabyWalk, "entities/turtle/baby", numberedNames("shamble", 4)},'),

    (TURTLE_HPP,
     "    float stepTimer{0.0f};",
     "    float stepTimer{0.0f};\n    float swimSoundTimer{0.0f};"),

    (TURTLE_CPP,
     "    pendingSounds.push_back(died ? MobSound::TurtleDeath : MobSound::TurtleHurt);",
     "    if (isBaby()) {\n"
     "        pendingSounds.push_back(died ? MobSound::TurtleBabyDeath : MobSound::TurtleBabyHurt);\n"
     "    } else {\n"
     "        pendingSounds.push_back(died ? MobSound::TurtleDeath : MobSound::TurtleHurt);\n"
     "    }"),

    (TURTLE_CPP,
     "            pendingSounds.push_back(MobSound::TurtleWalk);",
     "            pendingSounds.push_back(isBaby() ? MobSound::TurtleBabyWalk\n"
     "                                             : MobSound::TurtleWalk);"),

    (TURTLE_CPP,
     "        soundTimer = randomRange(10.0f, 25.0f);\n    }\n}",
     "        soundTimer = randomRange(10.0f, 25.0f);\n    }\n"
     "    if (inWater && wantsToMove) {   // splashing flippers now and then\n"
     "        swimSoundTimer -= dt;\n"
     "        if (swimSoundTimer <= 0.0f) {\n"
     "            pendingSounds.push_back(MobSound::TurtleSwim);\n"
     "            swimSoundTimer = randomRange(4.0f, 9.0f);\n"
     "        }\n"
     "    }\n}"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    if not os.path.exists(os.path.join(ROOT, TURTLE_CPP)):
        print("Run apply_turtle.py first (Turtle.cpp not found).")
        return 1

    for asset in ("assets/audio/entities/turtle/swim/swim1.ogg",
                  "assets/audio/entities/turtle/baby/hurt1.ogg",
                  "assets/audio/entities/turtle/baby/death1.ogg",
                  "assets/audio/entities/turtle/baby/shamble1.ogg"):
        if not os.path.exists(os.path.join(ROOT, asset)):
            print("warning: missing asset " + asset)

    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_turtle2"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Turtle sounds applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
