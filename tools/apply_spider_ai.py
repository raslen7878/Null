#!/usr/bin/env python3
"""
apply_spider_ai.py - second spider patch: pathfinding and AI follow-ups.

Run it AFTER apply_spider_fix.py, from the project root (the folder that contains src/):

    python3 apply_spider_ai.py            # apply
    python3 apply_spider_ai.py --revert   # restore the original files

What was wrong, and what changes

  * The path finder treats every mob as a 1x1 block. The spider is 1.4 blocks
    wide, so paths hugging walls and corners made it scrape and get stuck.
    findPath now has an optional `wideBody` flag (off by default, so the zombie
    and the other mobs are NOT affected). For the spider it
      - refuses cells squeezed between two walls one block apart (it cannot fit),
      - adds a cost to cells next to a wall, so paths keep to open ground.
    ChasePlayer gets setWideBody(); Spider turns it on in its constructor.
  * ChasePlayer treats a player within 3 blocks as "seen" even through a wall.
    The new leap attack therefore could pounce at a wall. The leap now also
    needs a real line of sight (Vision::canSee).
  * Wall climbing: a hunting spider that merely scrapes a wall while following
    its path no longer starts climbing it. It climbs when it has to step up, or
    when the player is higher than it. Wandering spiders still climb like vanilla.

Nothing is written unless EVERY check matches. Originals go to .spider_ai_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
AI_DIR = SRC / "entities" / "ai"
SPIDER_DIR = SRC / "entities" / "mobs" / "hostile" / "spider"
BACKUP = ROOT / ".spider_ai_backup"

TARGETS = {
    "Spider.cpp": SPIDER_DIR / "Spider.cpp",
    "Pathfinder.hpp": AI_DIR / "Pathfinder.hpp",
    "Pathfinder.cpp": AI_DIR / "Pathfinder.cpp",
    "ChasePlayer.hpp": AI_DIR / "ChasePlayer.hpp",
    "ChasePlayer.cpp": AI_DIR / "ChasePlayer.cpp",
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
# Pathfinder.hpp
# =========================================================================
PF_HPP_OLD = "                           int maxExpansions = 900);\n"
PF_HPP_NEW = ("                           int maxExpansions = 900, bool wideBody = false);\n"
              "// wideBody: for mobs wider than one block (spider). Such a mob is kept away from\n"
              "// walls and never routed between two walls that are one block apart.\n")

# =========================================================================
# Pathfinder.cpp
# =========================================================================
PF_GRID_OLD = ("    const World& world;\n\n"
               "    bool solid(int x, int y, int z) const { return world.isSolidAtBlock(x, y, z); }\n")
PF_GRID_NEW = '''    const World& world;
    bool wide{false};  // body wider than one block (spider)

    bool solid(int x, int y, int z) const { return world.isSolidAtBlock(x, y, z); }

    // A body about 1.4 blocks wide cannot squeeze between two walls one block apart.
    bool tight(int x, int y, int z) const {
        return (solid(x - 1, y, z) && solid(x + 1, y, z))
            || (solid(x, y, z - 1) && solid(x, y, z + 1));
    }

    bool nearWall(int x, int y, int z) const {
        return solid(x - 1, y, z) || solid(x + 1, y, z)
            || solid(x, y, z - 1) || solid(x, y, z + 1);
    }
'''

PF_NEIGHBORS_OLD = ("            out.push_back({nx, y + 1, nz, 1.5f});  // step up one block\n"
                    "        }\n    }\n}\n")
PF_NEIGHBORS_NEW = '''            out.push_back({nx, y + 1, nz, 1.5f});  // step up one block
        }
    }

    if (grid.wide) {
        out.erase(std::remove_if(out.begin(), out.end(),
                                 [&](const Neighbor& n) { return grid.tight(n.x, n.y, n.z); }),
                  out.end());
        for (Neighbor& n : out) {
            if (grid.nearWall(n.x, n.y, n.z)) n.cost += 1.5f;  // prefer open ground
        }
    }
}
'''

PF_SIG_OLD = ("std::vector<Vec3> findPath(const World& world, Vec3 startFeet, Vec3 goalFeet, "
              "int maxExpansions) {\n    const Grid grid{world};\n")
PF_SIG_NEW = ("std::vector<Vec3> findPath(const World& world, Vec3 startFeet, Vec3 goalFeet, "
              "int maxExpansions,\n                           bool wideBody) {\n"
              "    const Grid grid{world, wideBody};\n")

# =========================================================================
# ChasePlayer
# =========================================================================
CP_HPP_UPDATE_OLD = "                float deltaTime, Vec3& direction, bool& wantsJump);\n"
CP_HPP_UPDATE_NEW = (CP_HPP_UPDATE_OLD +
                     "\n    // For mobs wider than one block (spider): paths keep away from walls.\n"
                     "    void setWideBody(bool wide) { wideBody = wide; }\n")
CP_HPP_MEMBER_OLD = "    std::vector<Vec3> path;\n"
CP_HPP_MEMBER_NEW = "    bool wideBody{false};\n\n    std::vector<Vec3> path;\n"

CP_CPP_OLD = "        path = Pathfinder::findPath(world, selfFeet, goal);\n"
CP_CPP_NEW = "        path = Pathfinder::findPath(world, selfFeet, goal, 900, wideBody);\n"

# =========================================================================
# Spider.cpp
# =========================================================================
SP_INCLUDE_OLD = '#include "Player.hpp"\n'
SP_INCLUDE_NEW = '#include "Player.hpp"\n#include "entities/ai/Vision.hpp"\n'

SP_CONST_OLD = "constexpr float EyeHeight = 0.55f;\n"
SP_CONST_NEW = "constexpr float EyeHeight = 0.55f;\nconstexpr float PlayerEyeHeight = 1.62f;\n"

SP_CTOR_OLD = "    jumpTimer = randomRange(0.7f, 1.6f);   // leap cooldown\n"
SP_CTOR_NEW = SP_CTOR_OLD + "    chase.setWideBody(true);   // 1.4 blocks wide: keep its paths off the walls\n"

SP_LEAP_OLD = ("               && std::abs(playerPosition.y - position.y) < 1.0f) {\n"
               "        leapDirX = toPlayerX / playerDistance;\n")
SP_LEAP_NEW = '''               && std::abs(playerPosition.y - position.y) < 1.0f
               && Vision::canSee(
                      world, Vec3{position.x, position.y + EyeHeight, position.z},
                      Vec3{playerPosition.x, playerPosition.y + PlayerEyeHeight,
                           playerPosition.z})) {
        leapDirX = toPlayerX / playerDistance;
'''

SP_CLIMB_OLD = "    climbing = !leaping && moving && collidedHorizontally;\n"
SP_CLIMB_NEW = '''    // While hunting, climb only when it helps (a step up, or the player is higher);
    // a wide spider scraping along a wall must not start climbing it.
    const bool playerAbove = hunting && playerPosition.y > position.y + 0.6f;
    const bool wantsClimb = hunting ? (wantsJump || playerAbove) : true;
    climbing = !leaping && moving && collidedHorizontally && wantsClimb;
'''


def build():
    texts = {}
    for key, path in TARGETS.items():
        if not path.exists():
            raise PatchError(f"{path} not found - run this from the project root.")
        texts[key] = path.read_text(encoding="utf-8")

    if "LeapMinDistance" not in texts["Spider.cpp"]:
        raise PatchError("Spider.cpp does not have the leap code - run "
                         "apply_spider_fix.py first.")
    if "setWideBody" in texts["Spider.cpp"]:
        raise PatchError("Spider.cpp already has setWideBody - the patch looks already applied.")

    texts["Pathfinder.hpp"] = sub(texts["Pathfinder.hpp"], PF_HPP_OLD, PF_HPP_NEW,
                                  "Pathfinder.hpp")

    t = texts["Pathfinder.cpp"]
    t = sub(t, PF_GRID_OLD, PF_GRID_NEW, "Pathfinder.cpp")
    t = sub(t, PF_NEIGHBORS_OLD, PF_NEIGHBORS_NEW, "Pathfinder.cpp")
    t = sub(t, PF_SIG_OLD, PF_SIG_NEW, "Pathfinder.cpp")
    texts["Pathfinder.cpp"] = t

    t = texts["ChasePlayer.hpp"]
    t = sub(t, CP_HPP_UPDATE_OLD, CP_HPP_UPDATE_NEW, "ChasePlayer.hpp")
    t = sub(t, CP_HPP_MEMBER_OLD, CP_HPP_MEMBER_NEW, "ChasePlayer.hpp")
    texts["ChasePlayer.hpp"] = t

    texts["ChasePlayer.cpp"] = sub(texts["ChasePlayer.cpp"], CP_CPP_OLD, CP_CPP_NEW,
                                   "ChasePlayer.cpp")

    t = texts["Spider.cpp"]
    t = sub(t, SP_INCLUDE_OLD, SP_INCLUDE_NEW, "Spider.cpp")
    t = sub(t, SP_CONST_OLD, SP_CONST_NEW, "Spider.cpp")
    t = sub(t, SP_CTOR_OLD, SP_CTOR_NEW, "Spider.cpp")
    t = sub(t, SP_LEAP_OLD, SP_LEAP_NEW, "Spider.cpp")
    t = sub(t, SP_CLIMB_OLD, SP_CLIMB_NEW, "Spider.cpp")
    texts["Spider.cpp"] = t
    return texts


def revert():
    if not BACKUP.exists():
        print("No .spider_ai_backup/ folder - nothing to revert.")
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
