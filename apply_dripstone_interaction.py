#!/usr/bin/env python3
"""apply_dripstone_interaction.py - dripping, growing and falling pointed dripstone.

    python3 apply_dripstone_interaction.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_interaction.py               (patches)
    python3 apply_dripstone_interaction.py --revert

Run after apply_pointed_dripstone_v2.py. Works in every world (it does not touch generation).

What it adds (written from what pointed dripstone does in Minecraft: the idea, not its code):

  DRIPPING   A free-hanging stalactite tip (nothing under it) forms a drop now and then.
             With a water SOURCE over the rock the stalactite hangs from the chance is about
             one drop per 22 s per tip, otherwise about one per 135 s. The game gets an
             event with the position of the tip (particles and the drip sound are yours).
  GROWTH     A stalactite that hangs from a dripstone block with a water source right over
             it grows, very slowly (about once per 100 minutes per stalactite): half of the
             time its tip gets one cell longer, otherwise a stalagmite grows (or gets one cell
             taller) on the first solid ground under it, within 10 blocks. When a growing tip
             touches the tip of the opposite kind, the two merge. Only near the player.
  FALLING    A stalactite that loses its support (the rock above it, or a cell above it, is
             broken) falls: its cells vanish and the game gets an event with the column, the
             tip, the landing block and the length. stalactiteDamage() turns a fall distance
             into the damage, like Minecraft: min(40, floor(ceil(distance - 1) * max(length, 6))).
  STALAGMITE The numbers for the player's fall damage on a stalagmite tip are exported:
             StalagmiteFallDistanceBonus = 2.5 blocks more and StalagmiteDamageMultiplier = 2.

It does NOT draw the drops, play sounds, hurt the player or call anything by itself: those
need the particle, sound and player code. The events are std::functions in
dripstoneEvents(); the manager is updated once per frame, next to updateFarming():

    // main.cpp (once)
    static DripstoneManager dripstone;
    dripstoneEvents().onDrip = [&](int x, int y, int z, bool lava) { /* spawn a drop, play drip */ };
    dripstoneEvents().onStalactiteFall = [&](int x, int z, int topY, int tipY, int landingY, int length) {
        /* if the player stands in column (x, z) below the tip: hurt by
           stalactiteDamage(length, tipY - playerHeadY) */ };
    // every frame, with the player position:
    dripstone.update(world, playerBlockX, playerBlockY, playerBlockZ, deltaTime);

Touches: src/BlockInteraction.hpp, src/BlockInteraction.cpp (backups: .before_dripstone_interaction)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_INTERACTION"
BACKUP_SUFFIX = ".before_dripstone_interaction"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


HPP_CODE = r'''

// DRIPSTONE_INTERACTION: what pointed dripstone does while the game runs. The manager only
// changes blocks and calls the events below; the particles, the sounds and the damage are
// done by the callbacks you give it (set them once, see apply_dripstone_interaction.py).
struct DripstoneEvents {
    // A drop forms at the tip of a stalactite (the tip cell). `lava` is for a lava source.
    std::function<void(int x, int y, int z, bool lava)> onDrip;
    // A stalactite broke loose: its cells from topY down to tipY (inclusive) are gone and the
    // tip lands on the block at landingY. `length` is the number of cells it had.
    std::function<void(int x, int z, int topY, int tipY, int landingY, int length)> onStalactiteFall;
    // A new cell of pointed dripstone grew at (x, y, z).
    std::function<void(int x, int y, int z)> onGrow;
};
DripstoneEvents& dripstoneEvents();

// Damage of a falling stalactite on a creature: `fallDistance` is how far the tip fell before
// it reached the creature, `length` the number of cells (half hearts, at most 40).
int stalactiteDamage(int length, float fallDistance);

// Falling on the tip of a stalagmite: the fall counts this much longer, and the damage is
// multiplied (a 3 block fall already hurts).
constexpr float StalagmiteFallDistanceBonus = 2.5f;
constexpr float StalagmiteDamageMultiplier = 2.0f;
inline bool isStalagmiteTip(Block block) { return block == Block::PointedDripstoneUpTip; }

class DripstoneManager {
public:
    // Once per frame. Looks at the stalactites around the player about once per second.
    void update(World& world, int centerX, int centerY, int centerZ, float deltaTime);
    // One look: `unit` gives random numbers in [0, 1) (the tests give their own).
    void scan(World& world, int centerX, int centerY, int centerZ,
              const std::function<float()>& unit) const;

private:
    float timer{0.0f};
};
'''

OLD_CLEAR = '''void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    for (int step = 0; step < 24; ++step) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) break;
        if (isStalagmiteBlock(block) != (direction > 0)) break;
        world.setBlockAtWorld(x, y, z, Block::Air);
        y += direction;
    }
    refreshPointedCell(world, x, y, z);
}
'''

NEW_CLEAR = '''// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it
// landed (the first block under the tip that is not air, water or a plant).
void announceStalactiteFall(World& world, int x, int z, int topY, int tipY) {
    const DripstoneEvents& events = dripstoneEvents();
    if (!events.onStalactiteFall) return;
    int landingY = tipY - 1;
    for (int y = tipY - 1; y >= 0; --y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block)) break;
        landingY = y;
        if (block != Block::Air && !isAnyWater(block)
            && (!isPlantBlock(block) || isPointedDripstone(block))) {
            break;
        }
    }
    events.onStalactiteFall(x, z, topY, tipY, landingY, topY - tipY + 1);
}

void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    const int firstY = y;
    int removed = 0;
    for (int step = 0; step < 24; ++step) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block)) break;
        if (isStalagmiteBlock(block) != (direction > 0)) break;
        world.setBlockAtWorld(x, y, z, Block::Air);
        ++removed;
        y += direction;
    }
    if (removed > 0 && direction < 0) announceStalactiteFall(world, x, z, firstY, firstY - removed + 1);
    refreshPointedCell(world, x, y, z);
}
'''

CPP_CODE = r'''// ----- dripstone behaviour (DRIPSTONE_INTERACTION) ----------------------------------
//
// Written from what pointed dripstone does in Minecraft (the idea, not its code): drops form at
// the tips of stalactites, stalactites with water over their rock grow very slowly (and grow
// stalagmites under them), and stalactites that lose their rock fall.
DripstoneEvents& dripstoneEvents() {
    static DripstoneEvents events;
    return events;
}

int stalactiteDamage(int length, float fallDistance) {
    const int perBlock = std::max(length, 6);
    const int distance = static_cast<int>(std::ceil(fallDistance - 1.0f));
    if (distance < 0) return 0;
    return std::min(distance * perBlock, 40);
}

namespace {

constexpr float DripStepSeconds = 1.0f;             // how often the stalactites are looked at
constexpr float DripChanceWet = 0.045f;             // per second, tip with water above its rock
constexpr float DripChanceDry = 0.0074f;            // per second, any other free tip
// One random tick in 4096 per block per game tick, 3 per section, 20 ticks per second, and
// 0.011377778 per tick to grow: about once per 100 minutes. Multiply to speed it up.
constexpr float GrowthChancePerSecond = 0.0001667f;
constexpr float GrowthSpeed = 1.0f;
constexpr int GrowthMaxLength = 7;                  // a stalactite longer than this does not grow
constexpr int StalagmiteSearch = 10;                // blocks under the tip where a stalagmite grows
constexpr int WaterSearch = 11;                     // blocks up the stalactite to its rock

bool dripIsStalactite(Block block) {
    return isPointedDripstone(block) && !isStalagmiteBlock(block);
}

float dripRandom() {
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator);
}

// A stalactite tip with nothing under it: a drop can form there.
bool dripFreeTip(World& world, int x, int y, int z, Block block) {
    if (!dripIsStalactite(block) || pointedThickness(block) != PointedThickness::Tip) return false;
    Block below = Block::Air;
    return world.tryGetBlockAtWorld(x, y - 1, z, below) && below == Block::Air;
}

// Is there a water source over the rock that the stalactite ending in the tip at (x, y, z)
// hangs from?
bool dripWaterOverRoot(World& world, int x, int y, int z) {
    for (int i = 1; i <= WaterSearch; ++i) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y + i, z, block)) return false;
        if (dripIsStalactite(block)) continue;
        if (isPointedDripstone(block)) return false;   // a stalagmite: this is not a stalactite
        Block over = Block::Air;
        return world.tryGetBlockAtWorld(x, y + i + 1, z, over) && over == Block::Water;
    }
    return false;
}

// The cell in front of a tip is free (air) or holds the unmerged tip of the opposite kind.
bool dripCanTipGrow(World& world, int x, int y, int z, bool up) {
    Block front = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + (up ? 1 : -1), z, front)) return false;
    if (isAnyWater(front)) return false;
    if (front == Block::Air) return true;
    return front == (up ? Block::PointedDripstoneDownTip : Block::PointedDripstoneUpTip);
}

// One cell longer from the tip at (x, y, z), in the direction of the tip: into free space, or
// into the tip of the opposite kind (then both become merged tips).
void dripGrowFrom(World& world, int x, int y, int z, bool up) {
    const int step = up ? 1 : -1;
    Block target = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + step, z, target)) return;
    const Block opposite = up ? Block::PointedDripstoneDownTip : Block::PointedDripstoneUpTip;
    const DripstoneEvents& events = dripstoneEvents();
    if (target == opposite) {
        const int stalactiteY = up ? y + step : y;
        const int stalagmiteY = up ? y : y + step;
        world.setBlockAtWorld(x, stalactiteY, z, Block::PointedDripstoneDownTipMerge);
        world.setBlockAtWorld(x, stalagmiteY, z, Block::PointedDripstoneUpTipMerge);
        refreshPointedColumn(world, x, stalactiteY + 1, z, 1);
        refreshPointedColumn(world, x, stalagmiteY - 1, z, -1);
        if (events.onGrow) events.onGrow(x, y + step, z);
    } else if (target == Block::Air || target == Block::Water) {
        world.setBlockAtWorld(x, y + step, z,
                              up ? Block::PointedDripstoneUpTip : Block::PointedDripstoneDownTip);
        refreshPointedColumn(world, x, y, z, -step);   // the old tip is not a tip any more
        if (events.onGrow) events.onGrow(x, y + step, z);
    }
}

// A stalagmite grows under the tip at (x, tipY, z): the tip of one that is already there gets
// one cell taller, or a new one starts on the first solid ground within a few blocks. Water
// or a solid block in the way stops the search.
void dripGrowStalagmiteBelow(World& world, int x, int tipY, int z) {
    for (int i = 1; i <= StalagmiteSearch; ++i) {
        const int y = tipY - i;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || isAnyWater(block)) return;
        if (block == Block::PointedDripstoneUpTip && dripCanTipGrow(world, x, y, z, true)) {
            dripGrowFrom(world, x, y, z, true);
            return;
        }
        Block ground = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, ground)) return;
        const bool sturdy = (world.isSolidAtBlock(x, y - 1, z) && !isPointedDripstone(ground))
            || (isPointedDripstone(ground) && isStalagmiteBlock(ground));
        if (sturdy && !isAnyWater(ground)) {
            dripGrowFrom(world, x, y - 1, z, true);   // grows into (x, y, z)
            return;
        }
        if (block != Block::Air && (!isPlantBlock(block) || isPointedDripstone(block))) return;
    }
}

// The stalactite whose top cell is (x, y, z) hangs from a dripstone block with a water source
// right over it: it may grow.
void dripTryGrow(World& world, int x, int y, int z, Block top, const std::function<float()>& unit) {
    Block rock = Block::Air;
    Block over = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + 1, z, rock) || rock != Block::DripstoneBlock) return;
    if (!world.tryGetBlockAtWorld(x, y + 2, z, over) || over != Block::Water) return;

    int tipY = y;
    if (pointedThickness(top) != PointedThickness::Tip) {
        bool found = false;
        for (int i = 1; i < GrowthMaxLength; ++i) {
            Block cell = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y - i, z, cell) || !dripIsStalactite(cell)) return;
            if (pointedThickness(cell) == PointedThickness::Tip) {
                tipY = y - i;
                found = true;
                break;
            }
        }
        if (!found) return;   // a merged tip does not grow
    }
    if (!dripCanTipGrow(world, x, tipY, z, false)) return;
    if (unit() < 0.5f) {
        dripGrowFrom(world, x, tipY, z, false);
    } else {
        dripGrowStalagmiteBelow(world, x, tipY, z);
    }
}

}  // namespace

void DripstoneManager::scan(World& world, int centerX, int centerY, int centerZ,
                            const std::function<float()>& unit) const {
    constexpr int ScanRadius = 16;
    constexpr int ScanDepth = 12;
    const DripstoneEvents& events = dripstoneEvents();
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height - 3; ++y) {
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) || !dripIsStalactite(block)) continue;
                if (events.onDrip && dripFreeTip(world, x, y, z, block)) {
                    const float chance = dripWaterOverRoot(world, x, y, z) ? DripChanceWet : DripChanceDry;
                    if (unit() < chance * DripStepSeconds) events.onDrip(x, y, z, false);
                }
                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(x, y + 1, z, above) && !dripIsStalactite(above)
                    && unit() < GrowthChancePerSecond * GrowthSpeed * DripStepSeconds) {
                    dripTryGrow(world, x, y, z, block, unit);
                }
            }
        }
    }
}

void DripstoneManager::update(World& world, int centerX, int centerY, int centerZ, float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    timer += std::min(deltaTime, 0.25f);
    if (timer < DripStepSeconds) return;
    timer -= DripStepSeconds;
    static const std::function<float()> random = dripRandom;
    scan(world, centerX, centerY, centerZ, random);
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


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    hpp_path, cpp_path = find("BlockInteraction.hpp"), find("BlockInteraction.cpp")
    for label, path in (("BlockInteraction.hpp", hpp_path), ("BlockInteraction.cpp", cpp_path)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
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

    hpp = Patch(hpp_path)
    cpp = Patch(cpp_path)
    if MARK in hpp.text and MARK in cpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "refreshPointedColumn" not in cpp.text:
        print("ERROR: run apply_pointed_dripstone_v2.py first (the shapes and the break logic).")
        return 1
    for name in ("DripstoneManager", "dripstoneEvents", "stalactiteDamage"):
        if name in hpp.text or name in cpp.text:
            print("ERROR: '%s' already exists" % name)
            return 1

    try:
        hpp.replace('#include "DroppedItems.hpp"\n', '#include "Chunk.hpp"\n#include "DroppedItems.hpp"\n',
                    "include")
        hpp.replace("    bool addFire(World& world, int x, int y, int z);\n};\n",
                    "    bool addFire(World& world, int x, int y, int z);\n};\n" + HPP_CODE,
                    "end of FireManager")
        cpp.replace(OLD_CLEAR, NEW_CLEAR, "clearDripstoneColumn")
        cpp.replace("// BED: places both halves; the head goes in the direction the player is looking.\n"
                    "bool placeBed(",
                    CPP_CODE +
                    "// BED: places both halves; the head goes in the direction the player is looking.\n"
                    "bool placeBed(",
                    "before placeBed")
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in hpp_path.read_text(encoding="utf-8") and MARK in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone interaction applied.")
    print("Next: connect the events and the manager in main.cpp (see the top of this script).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
