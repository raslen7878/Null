#!/usr/bin/env python3
"""MOO_SPAWN_KEY: debug keys that spawn a Mooshroom in front of you (src/main.cpp).

    B            red Mooshroom   }  appears 2.5 blocks in front of the player, like the
    Y            brown Mooshroom }  nautilus (V) and goat (U) keys
    Left Shift   held while pressing: a baby

The keys do nothing while the inventory or crafting screen is open.

Needs apply_mooshroom.py to have been applied first (CowModel::Variant::MooshroomRed).
If you ever revert apply_mooshroom.py, revert this one FIRST.

Usage (project root):
    python3 apply_mooshroom_key.py --dry-run
    python3 apply_mooshroom_key.py
    python3 apply_mooshroom_key.py --revert
Backup: src/main.cpp.before_mooshroom_key.   Then rebuild:  cmake --build build
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "MOO_SPAWN_KEY"
SUFFIX = ".before_mooshroom_key"
ANCHOR = "        spawnGoatKeyWasDown = spawnGoatKeyDown;\n"

INSERT = '''        // MOO_SPAWN_KEY: B spawns a red Mooshroom 2.5 blocks in front of the player, Y a brown
        // one (hold Left Shift for a baby), like the nautilus (V) and goat (U) keys.
        static bool spawnMooshroomKeyWasDown = false;
        static bool spawnBrownMooshroomKeyWasDown = false;
const bool spawnMooshroomKeyDown = glfwGetKey(window, GLFW_KEY_R) == GLFW_PRESS;
        const bool spawnBrownMooshroomKeyDown = glfwGetKey(window, GLFW_KEY_Y) == GLFW_PRESS;
        if (((spawnMooshroomKeyDown && !spawnMooshroomKeyWasDown)
             || (spawnBrownMooshroomKeyDown && !spawnBrownMooshroomKeyWasDown))
            && !inventoryOpen && !craftingOpen) {
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            const bool babyMooshroom = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
            entityManager.spawn(std::make_unique<Cow>(
                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f},
                spawnBrownMooshroomKeyDown ? CowModel::Variant::MooshroomBrown
                                           : CowModel::Variant::MooshroomRed,
                babyMooshroom));
        }
        spawnMooshroomKeyWasDown = spawnMooshroomKeyDown;
        spawnBrownMooshroomKeyWasDown = spawnBrownMooshroomKeyDown;
'''


class PatchError(Exception):
    pass


def patch(text):
    if text.count(ANCHOR) != 1:
        raise PatchError("anchor (the goat spawn key) expected exactly 1 match, found %d" % text.count(ANCHOR))
    for key in ("GLFW_KEY_R", "GLFW_KEY_Y"):
        if re.search(key + r"\b", text):   # whole name: GLFW_KEY_B is not GLFW_KEY_BACKSPACE
            raise PatchError("%s is already used somewhere in main.cpp; pick another key" % key)
    return text.replace(ANCHOR, ANCHOR + INSERT, 1)


def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "main.cpp").exists():
            return candidate
    sys.exit("Run from the project root (src/main.cpp not found).")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = find_root()
    path = root / "src" / "main.cpp"
    backup = path.with_name(path.name + SUFFIX)

    if args.revert:
        if backup.exists():
            shutil.copy2(backup, path)
            backup.unlink()
            print("restored src/main.cpp")
        else:
            print("no backup found, nothing to revert")
        return 0

    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    cow_model = root / "src" / "entities" / "mobs" / "passive" / "cow" / "CowModel.hpp"
    if not cow_model.exists() or "MooshroomRed" not in cow_model.read_text(encoding="utf-8"):
        print("ERROR: CowModel::Variant::MooshroomRed not found. Apply apply_mooshroom.py first.\n"
              "Nothing was written.")
        return 1
    try:
        new = patch(text)
    except PatchError as error:
        print("ERROR: src/main.cpp -> %s\nNothing was written. Send me the current src/main.cpp." % error)
        return 1
    if args.dry_run:
        print("The edit point was found exactly once. Nothing was written.")
        return 0
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new, encoding="utf-8")
    print("patched src/main.cpp (backup: %s)" % backup.name)
    print("Rebuild:  cmake --build build")
    print("In game: B = red Mooshroom, Y = brown Mooshroom (hold Left Shift for a baby).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
