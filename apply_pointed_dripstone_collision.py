#!/usr/bin/env python3
"""apply_pointed_dripstone_collision.py - pointed dripstone becomes solid for the player.

    python3 apply_pointed_dripstone_collision.py --dry-run     (checks every patch, writes nothing)
    python3 apply_pointed_dripstone_collision.py               (patches)
    python3 apply_pointed_dripstone_collision.py --revert

Until now pointed dripstone had no collision (like a flower): you walked through stalagmites and
stalactites. With this, as in Minecraft:

  * the shapes are Minecraft's narrow boxes (sixteenths of a block):
        tip         6 wide   (stalagmite tip: 11 tall; stalactite tip: from 5 up to the top;
                              merged tip: the whole height)
        frustum     8 wide   middle 10 wide   base 12 wide
    The box is nudged inside its cell with the SAME hash the sprite is drawn with
    (Chunk::addPlant), so you hit what you see;
  * you stand on top of a stalagmite tip (at 11/16 of its cell), bump your head on a stalactite,
    and walk around thin columns (the player is 0.6 wide);
  * landing on a tip uses the stalagmite bonus already wired in main.cpp (+2.5 blocks, damage x2);
  * a player who is already inside a pointed box (a saved world from before, or a block placed
    around him) can still move out of it, he is never trapped.

Only the player collides. Mobs, items, water and the rest of the game still see pointed dripstone as
passable: World::isSolidAtBlock() is not changed.

Touches: src/Player.hpp, src/Player.cpp (backups: .before_pointed_collision)
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_COLLISION"
BACKUP_SUFFIX = ".before_pointed_collision"


def find(name, must_contain=None):
    direct = Path("src") / name
    candidates = [direct] if direct.exists() else []
    if not candidates:
        candidates = sorted(p for p in Path(".").rglob(name)
                            if "build" not in p.parts and not any(part.startswith(".") for part in p.parts))
    if must_contain:
        candidates = [c for c in candidates
                      if must_contain in c.read_text(encoding="utf-8", errors="ignore")]
    return candidates[0] if candidates else None


HELPERS = '''
// DRIPSTONE_COLLISION: pointed dripstone is solid for the player, with Minecraft's narrow boxes
// (sixteenths of a block): a tip is 6 wide (a stalagmite tip 11 tall, a stalactite tip from 5 up
// to the top, a merged tip the whole height), a frustum 8, a middle 10, a base 12. The box is
// nudged inside its cell with the same hash the sprite is drawn with (Chunk::addPlant), so you
// hit what you see.
struct SolidBox {
    float minX;
    float maxX;
    float minY;
    float maxY;
    float minZ;
    float maxZ;
};

bool pointedDripstoneBox(Block block, int x, int y, int z, SolidBox& box) {
    if (!isPointedDripstone(block)) return false;
    std::uint32_t hash = static_cast<std::uint32_t>(x) * 3129871U
        ^ static_cast<std::uint32_t>(z) * 116129781U;
    hash ^= hash >> 15U;
    hash *= 0x2c1b3c6dU;
    hash ^= hash >> 12U;
    const float centerX = static_cast<float>(x) + 0.5f
        + (static_cast<float>(hash & 0xffU) / 255.0f - 0.5f) * 0.5f;
    const float centerZ = static_cast<float>(z) + 0.5f
        + (static_cast<float>((hash >> 8U) & 0xffU) / 255.0f - 0.5f) * 0.5f;
    float halfWidth = 3.0f / 16.0f;
    float low = 0.0f;
    float high = 1.0f;
    switch (pointedThickness(block)) {
    case PointedThickness::Frustum: halfWidth = 4.0f / 16.0f; break;
    case PointedThickness::Middle: halfWidth = 5.0f / 16.0f; break;
    case PointedThickness::Base: halfWidth = 6.0f / 16.0f; break;
    case PointedThickness::Tip:
        if (isStalagmiteBlock(block)) high = 11.0f / 16.0f;
        else low = 5.0f / 16.0f;
        break;
    default: break;   // a merged tip: 6 wide, the whole height
    }
    box = {centerX - halfWidth, centerX + halfWidth, static_cast<float>(y) + low,
           static_cast<float>(y) + high, centerZ - halfWidth, centerZ + halfWidth};
    return true;
}

// Does the box of the player (feet, width, height) overlap a box of pointed dripstone? Boxes can
// stick out of their cell by up to a quarter block, so the cells next to the player are looked at.
bool touchesPointedDripstone(const World& world, Vec3 feet, float halfWidth, float height) {
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth)) - 1;
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth)) + 1;
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth)) - 1;
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth)) + 1;
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY; y <= maxY; ++y) {
                Block block = Block::Air;
                SolidBox box{};
                if (!world.tryGetBlockAtWorld(x, y, z, block)
                    || !pointedDripstoneBox(block, x, y, z, box)) {
                    continue;
                }
                if (feet.x + halfWidth - CollisionEpsilon > box.minX
                    && feet.x - halfWidth + CollisionEpsilon < box.maxX
                    && feet.y + height - CollisionEpsilon > box.minY
                    && feet.y + CollisionEpsilon < box.maxY
                    && feet.z + halfWidth - CollisionEpsilon > box.minZ
                    && feet.z - halfWidth + CollisionEpsilon < box.maxZ) {
                    return true;
                }
            }
        }
    }
    return false;
}

// Where the player comes to rest after a vertical move into something solid: on top of what is
// under his feet (falling) or just under what is over his head (rising). Whole blocks give the
// top and bottom of their cell, pointed dripstone the top and bottom of its box. `candidate` is
// the position that collided.
float verticalRestingY(const World& world, Vec3 candidate, bool falling, bool withPointed,
                       float halfWidth, float height) {
    const float probe = falling ? candidate.y : candidate.y + height;   // the point that went in
    float best = falling ? std::floor(candidate.y) + 1.0f : std::floor(candidate.y + height) - height;
    bool found = false;
    const int minX = static_cast<int>(std::floor(candidate.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(candidate.x + halfWidth - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(candidate.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(candidate.z + halfWidth - CollisionEpsilon));
    const int cellY = static_cast<int>(std::floor(probe));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            if (world.isSolidAtBlock(x, cellY, z)) {
                const float edge = falling ? static_cast<float>(cellY + 1) : static_cast<float>(cellY) - height;
                best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                found = true;
            }
        }
    }
    if (withPointed) {
        for (int x = minX - 1; x <= maxX + 1; ++x) {
            for (int z = minZ - 1; z <= maxZ + 1; ++z) {
                Block block = Block::Air;
                SolidBox box{};
                if (!world.tryGetBlockAtWorld(x, cellY, z, block)
                    || !pointedDripstoneBox(block, x, cellY, z, box)) {
                    continue;
                }
                if (!(candidate.x + halfWidth - CollisionEpsilon > box.minX
                      && candidate.x - halfWidth + CollisionEpsilon < box.maxX
                      && candidate.z + halfWidth - CollisionEpsilon > box.minZ
                      && candidate.z - halfWidth + CollisionEpsilon < box.maxZ
                      && probe >= box.minY && probe < box.maxY)) {
                    continue;
                }
                const float edge = falling ? box.maxY : box.minY - height;
                best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                found = true;
            }
        }
    }
    return best;
}
'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def collect(failures, action):
    try:
        action()
    except PatchError as error:
        failures.append(str(error))


def patch_player(hpp, cpp, failures):
    collect(failures, lambda: hpp.replace(
        "    bool collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal) const;\n",
        "    // DRIPSTONE_COLLISION: withPointed = pointed dripstone counts as solid too.\n"
        "    bool collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal,\n"
        "                    bool withPointed = true) const;\n",
        "collidesAt declaration"))
    collect(failures, lambda: cpp.replace(
        "constexpr float FlyFastMultiplier = 4.0f;\n\n}\n",
        "constexpr float FlyFastMultiplier = 4.0f;\n" + HELPERS + "\n}\n",
        "end of the anonymous namespace"))
    collect(failures, lambda: cpp.replace(
        "bool Player::collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal) const {\n",
        "bool Player::collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal,\n"
        "                        bool withPointed) const {\n",
        "collidesAt definition"))
    # the end of collidesAt: after the loops, also test the pointed dripstone boxes
    def end_of_collides():
        match = re.search(r"(bool Player::collidesAt\(.*?\{\n.*?)(\n    return false;\n\}\n)", cpp.text, re.DOTALL)
        if match is None or "DRIPSTONE_COLLISION: the narrow boxes" in cpp.text:
            raise PatchError("Player.cpp: the end of collidesAt() was not recognised")
        cpp.text = (cpp.text[:match.end(1)]
                    + "\n    // DRIPSTONE_COLLISION: the narrow boxes of pointed dripstone\n"
                      "    if (withPointed && touchesPointedDripstone(world, feet, halfWidth, Height)) return true;"
                    + cpp.text[match.start(2):])
    collect(failures, end_of_collides)
    collect(failures, lambda: cpp.replace(
        "    const float step = distance / static_cast<float>(steps);\n",
        "    const float step = distance / static_cast<float>(steps);\n"
        "    // DRIPSTONE_COLLISION: a player who is already inside pointed dripstone can move out of it.\n"
        "    const float halfWidth = Width * 0.5f;\n"
        "    const bool withPointed = !(touchesPointedDripstone(world, feetPosition, halfWidth, Height)\n"
        "                               && !collidesAt(world, feetPosition, false, false));\n",
        "moveAxis step"))
    collect(failures, lambda: cpp.replace(
        "        if (!collidesAt(world, candidate, horizontalAxis)) {\n",
        "        if (!collidesAt(world, candidate, horizontalAxis, withPointed)) {\n",
        "moveAxis collision"))
    collect(failures, lambda: cpp.replace(
        "        if (axis == 1) {\n"
        "            if (step < 0.0f) {\n"
        "                feetPosition.y = std::floor(candidate.y) + 1.0f;\n"
        "            } else {\n"
        "                feetPosition.y = std::floor(candidate.y + Height) - Height;\n"
        "            }\n"
        "        }\n",
        "        if (axis == 1) {\n"
        "            // DRIPSTONE_COLLISION: pointed dripstone has boxes of its own height.\n"
        "            feetPosition.y = verticalRestingY(world, candidate, step < 0.0f, withPointed,\n"
        "                                              halfWidth, Height);\n"
        "        }\n",
        "vertical resting"))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    hpp_path, cpp_path = find("Player.hpp", "collidesAt"), find("Player.cpp", "collidesAt")
    chunk = find("Chunk.hpp", "pointedDripstoneAt")
    for label, path in (("Player.hpp", hpp_path), ("Player.cpp", cpp_path)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    if chunk is None:
        print("ERROR: run apply_pointed_dripstone_v2.py first (the pointed dripstone helpers).")
        return 1
    targets = [hpp_path, cpp_path]

    if args.revert:
        count = 0
        for path in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    hpp, cpp = Patch(hpp_path), Patch(cpp_path)
    if MARK in cpp.text:
        print("Already applied, nothing to do.")
        return 0
    failures = []
    patch_player(hpp, cpp, failures)
    if failures:
        print("ERROR: these anchors do not match your files:\n    - " + "\n    - ".join(failures)
              + "\nNothing was written. Send me the output of:\n"
                "  grep -n -B1 -A14 \"collidesAt\\|bool Player::moveAxis\" src/Player.hpp src/Player.cpp")
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    print("Rebuild. Walk into a stalagmite, stand on its tip, jump onto it from high up, and bump "
          "your head on a stalactite.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
