#!/usr/bin/env python3
"""
apply_spider_wander.py - third spider patch: wandering and leap tuning.

Run it AFTER apply_spider_fix.py and apply_spider_ai.py, from the project root
(the folder that contains src/):

    python3 apply_spider_wander.py            # apply
    python3 apply_spider_wander.py --revert   # restore the original files

What was wrong, and what changes

  * Wander walks blindly in a random direction for 2-5 seconds. With the wall
    climbing from the first patch, a spider that bumped into a wall or a tree
    simply climbed it. Now a wandering spider that hits something turns around
    (new Wander::turnAround()) and only a HUNTING spider climbs: when it must
    step up, or when the player is higher than it.
  * EntityPhysics uses gravity 24 (I had assumed 32), so the leap flew about
    4 blocks whatever the distance and overshot the player. The leap speed is
    now computed from the distance, so the spider lands on the player.

Nothing is written unless EVERY check matches. Originals go to .spider_wander_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
AI_DIR = SRC / "entities" / "ai"
SPIDER_DIR = SRC / "entities" / "mobs" / "hostile" / "spider"
BACKUP = ROOT / ".spider_wander_backup"

TARGETS = {
    "Spider.cpp": SPIDER_DIR / "Spider.cpp",
    "Wander.hpp": AI_DIR / "Wander.hpp",
    "Wander.cpp": AI_DIR / "Wander.cpp",
}


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


# =========================================================================
# Wander
# =========================================================================
WA_HPP_OLD = "    Vec3 update(float deltaTime);\n"
WA_HPP_NEW = (WA_HPP_OLD +
              "\n    // Call after bumping into a wall: head off in a roughly opposite direction.\n"
              "    void turnAround();\n")

WA_CPP_OLD = "    return direction;\n}\n"
WA_CPP_NEW = '''    return direction;
}

void Wander::turnAround() {
    const float away = std::atan2(direction.x, direction.z) + 3.14159265f;
    const float angle = away + randomRange(-1.0f, 1.0f);
    direction = {std::sin(angle), 0.0f, std::cos(angle)};
    timer = randomRange(1.5f, 4.0f);
}
'''

# =========================================================================
# Spider.cpp
# =========================================================================
SP_CONST_OLD = "constexpr float LeapSpeed = 7.5f;\n"
SP_CONST_NEW = ("constexpr float LeapSpeed = 7.5f;   // maximum\n"
                "constexpr float LeapFlightTime = 2.0f * LeapUpSpeed / 24.0f;  "
                "// EntityPhysics gravity is 24\n")

SP_LEAPSTART_OLD = ("        leapDirX = toPlayerX / playerDistance;\n"
                    "        leapDirZ = toPlayerZ / playerDistance;\n")
SP_LEAPSTART_NEW = '''        // Land on the player instead of flying past: the speed matches the distance.
        const float leapSpeed =
            std::clamp((playerDistance - 0.4f) / LeapFlightTime, 3.0f, LeapSpeed);
        leapDirX = toPlayerX / playerDistance * leapSpeed;   // horizontal velocity
        leapDirZ = toPlayerZ / playerDistance * leapSpeed;
'''

SP_LEAPMOVE_OLD = ("        velocity.x = leapDirX * LeapSpeed;\n"
                   "        velocity.z = leapDirZ * LeapSpeed;\n")
SP_LEAPMOVE_NEW = ("        velocity.x = leapDirX;\n"
                   "        velocity.z = leapDirZ;\n")

SP_CLIMB_OLD = ("    const bool wantsClimb = hunting ? (wantsJump || playerAbove) : true;\n"
                "    climbing = !leaping && moving && collidedHorizontally && wantsClimb;\n")
SP_CLIMB_NEW = '''    const bool wantsClimb = hunting && (wantsJump || playerAbove);
    climbing = !leaping && moving && collidedHorizontally && wantsClimb;
    // A wandering spider that bumps into something turns around instead of climbing.
    if (!hunting && !leaping && moving && collidedHorizontally) wander.turnAround();
'''


def build():
    texts = {}
    for key, path in TARGETS.items():
        if not path.exists():
            raise PatchError(f"{path} not found - run this from the project root.")
        texts[key] = path.read_text(encoding="utf-8")

    if "setWideBody" not in texts["Spider.cpp"]:
        raise PatchError("Spider.cpp is missing the earlier patches - run "
                         "apply_spider_fix.py and apply_spider_ai.py first.")
    if "turnAround" in texts["Spider.cpp"]:
        raise PatchError("Spider.cpp already calls turnAround - the patch looks "
                         "already applied.")

    texts["Wander.hpp"] = sub(texts["Wander.hpp"], WA_HPP_OLD, WA_HPP_NEW, "Wander.hpp")
    texts["Wander.cpp"] = sub(texts["Wander.cpp"], WA_CPP_OLD, WA_CPP_NEW, "Wander.cpp")

    t = texts["Spider.cpp"]
    t = sub(t, SP_CONST_OLD, SP_CONST_NEW, "Spider.cpp")
    t = sub(t, SP_LEAPSTART_OLD, SP_LEAPSTART_NEW, "Spider.cpp")
    t = sub(t, SP_LEAPMOVE_OLD, SP_LEAPMOVE_NEW, "Spider.cpp")
    t = sub(t, SP_CLIMB_OLD, SP_CLIMB_NEW, "Spider.cpp")
    texts["Spider.cpp"] = t
    return texts


def revert():
    if not BACKUP.exists():
        print("No .spider_wander_backup/ folder - nothing to revert.")
        return 1
    for key, path in TARGETS.items():
        saved = BACKUP / key
        if saved.exists():
            shutil.copy2(saved, path)
            print(f"restored  {path}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        texts = build()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        return 1
    BACKUP.mkdir(exist_ok=True)
    for key, path in TARGETS.items():
        shutil.copy2(path, BACKUP / key)
        path.write_text(texts[key], encoding="utf-8")
        print(f"patched   {path}")
    print("\nDone. Rebuild the project.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
