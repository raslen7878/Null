#!/usr/bin/env python3
"""
apply_spider_climb_fix.py - the spider climbs ONLY when a solid block is in front of it.

Run it AFTER apply_spider_climb.py, from the project root (the folder that contains src/):

    python3 apply_spider_climb_fix.py            # apply
    python3 apply_spider_climb_fix.py --revert   # restore the original file

What was wrong
  Climbing was allowed whenever the physics reported "collidedHorizontally".
  That flag can also come from rubbing along a wall at an angle or from the edge
  of an unloaded chunk, where there is no block in front of the spider.

What changes
  * The spider must really have a solid block on the side it is moving toward.
    That is checked at three heights of its body (just above the feet, middle,
    top), so a low step counts, and it keeps climbing until its feet are above
    the top of the wall and then walks over the edge.
  * Climbing needs BOTH that block and the collision, and a hunting spider
    still climbs only for a step-up or when the player is higher.
  * The same check decides which wall the spider turns to face.

Nothing is written unless EVERY check matches. The original goes to
.spider_climb_fix_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
SPIDER_CPP = SRC / "entities" / "mobs" / "hostile" / "spider" / "Spider.cpp"
BACKUP = ROOT / ".spider_climb_fix_backup"


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


# wallYawAt(): look at three heights, not only at the middle of the body
HELPER_OLD = ("        const int blockY = static_cast<int>(std::floor(position.y + 0.4f));\n"
              "        if (world.isSolidAtBlock(blockX, blockY, blockZ)) {\n")
HELPER_NEW = '''        // Three heights (just above the feet, middle, top): a low step counts, and the
        // wall still counts until the feet are above its top edge.
        bool solidAhead = false;
        for (const float rise : {0.02f, 0.45f, 0.85f}) {
            const int blockY = static_cast<int>(std::floor(position.y + rise));
            if (world.isSolidAtBlock(blockX, blockY, blockZ)) {
                solidAhead = true;
                break;
            }
        }
        if (solidAhead) {
'''

# update(): climbing needs a real block in front
CLIMB_OLD = "    climbing = !leaping && moving && collidedHorizontally && wantsClimb;\n"
CLIMB_NEW = '''    // Climb only when there really is a solid block in front of the spider.
    float wallYaw = 0.0f;
    const bool wallAhead = !leaping && moving
        && wallYawAt(world, position, direction.x, direction.z, wallYaw);
    climbing = !leaping && moving && collidedHorizontally && wantsClimb && wallAhead;
'''

# the pose block reuses the same result instead of probing twice
POSE_OLD = ("        float wallYaw = 0.0f;\n"
            "        if (wallYawAt(world, position, direction.x, direction.z, wallYaw)) {\n")
POSE_NEW = "        if (wallAhead) {\n"


def build():
    if not SPIDER_CPP.exists():
        raise PatchError(f"{SPIDER_CPP} not found - run this from the project root.")
    text = SPIDER_CPP.read_text(encoding="utf-8")
    if "climbBlend" not in text:
        raise PatchError("Spider.cpp has no climbing pose yet - run apply_spider_climb.py "
                         "(and the earlier patches) first.")
    if "wallAhead" in text:
        raise PatchError("Spider.cpp already has wallAhead - the patch looks already applied.")
    text = sub(text, HELPER_OLD, HELPER_NEW, "Spider.cpp")
    text = sub(text, CLIMB_OLD, CLIMB_NEW, "Spider.cpp")
    text = sub(text, POSE_OLD, POSE_NEW, "Spider.cpp")
    return text


def revert():
    saved = BACKUP / "Spider.cpp"
    if not saved.exists():
        print("No .spider_climb_fix_backup/ folder - nothing to revert.")
        return 1
    shutil.copy2(saved, SPIDER_CPP)
    print(f"restored  {SPIDER_CPP}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        text = build()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        return 1
    BACKUP.mkdir(exist_ok=True)
    shutil.copy2(SPIDER_CPP, BACKUP / "Spider.cpp")
    SPIDER_CPP.write_text(text, encoding="utf-8")
    print(f"patched   {SPIDER_CPP}")
    print("\nDone. Rebuild the project.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
