#!/usr/bin/env python3
"""apply_falling_stalactite.py - stalactites really fall (a visible column, damage, items).

    python3 apply_falling_stalactite.py --dry-run     (checks every patch, writes nothing)
    python3 apply_falling_stalactite.py               (patches)
    python3 apply_falling_stalactite.py --revert

Run after apply_dripstone_interaction.py, apply_pointed_dripstone_item.py and
apply_dripstone_wiring.py. Works in every world (it does not touch generation).

Before: when the rock a stalactite hangs from was broken, its cells vanished at once and the damage
was worked out at that instant. Now, like a falling block in Minecraft:

  * after 0.1 s the whole column lets go and falls with gravity (20 blocks/s^2): it moves down one
    cell at a time as real blocks, so it is drawn by the normal world renderer (no new model);
  * while it falls it hurts what it touches, ONCE each: the player and the mobs. The damage is the
    one of Minecraft: min(40, floor(ceil(fall distance - 1) * max(length, 6))) half hearts; the
    fall distance is how far the tip has fallen when it reaches the creature;
  * it passes through air, water and plants; it stops on anything else (the ground, a stalagmite);
  * when it lands, the cells break: the landing event gives the sound and the dust, and ONE ITEM
    drops per cell (pointed dripstone), like Minecraft;
  * a stalactite that has nothing above it (the rock is gone for any reason, a saved world that was
    closed while it was falling) is found by the once-a-second look around the player and falls too;
  * at most 24 columns fall at the same time; more than that vanish at once as before.
  Stalagmites still break at once (they have no weight).

Wiring (main.cpp, patched here): the landing event drops the items; a new event, onStalactiteTouch,
hurts the player and the mobs (it replaces the instant damage that the first wiring did).

Touches: src/BlockInteraction.hpp, src/BlockInteraction.cpp, src/main.cpp
Backups: <file>.before_falling_stalactite
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_FALLING"
BACKUP_SUFFIX = ".before_falling_stalactite"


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


HPP_IMPACT = '''// DRIPSTONE_FALLING: what a falling stalactite has touched so far (each creature is hurt once).
struct StalactiteImpact {
    bool playerHit{false};
    std::vector<const void*> hitEntities;
};

'''

HPP_EVENT = '''    std::function<void(int x, int y, int z)> onGrow;
    // A stalactite is falling (called after every cell it moves): its cells are topY (the top one)
    // down to tipY (the tip) at column (x, z), it has fallen `fallDistance` blocks so far and has
    // `length` cells. Hurt what it touches (use `impact` so that nothing is hurt twice).
    std::function<void(int x, int topY, int tipY, int z, float fallDistance, int length,
                       StalactiteImpact& impact)> onStalactiteTouch;
};
'''

DECLARATIONS = '''// DRIPSTONE_FALLING: stalactites that lose their rock fall as a column (defined further down).
bool stalactitesFall();
bool startStalactiteFall(World& world, int x, int topY, int z, int length);
bool dripIsStalactite(Block block);

'''

FALLING_BRANCH = '''void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    if (direction < 0 && stalactitesFall()) {   // DRIPSTONE_FALLING: it falls, it does not vanish
        int length = 0;
        for (int yy = y; length < 24; --yy) {
            Block cell = Block::Air;
            if (!world.tryGetBlockAtWorld(x, yy, z, cell) || !dripIsStalactite(cell)) break;
            ++length;
        }
        if (length > 0 && startStalactiteFall(world, x, y, z, length)) {
            refreshPointedCell(world, x, y - length, z);   // a tip below that touched it is plain again
            return;
        }
    }
'''

FALLING_CODE = '''// ----- falling stalactites (DRIPSTONE_FALLING) --------------------------------------
//
// When the rock a stalactite hangs from is gone, the whole column falls like a falling block: after
// a short delay it moves down one cell at a time (real blocks, so the world draws it), hurts what it
// touches (once each) and breaks when it lands: the cells go, the game is told (sound, dust, one item
// per cell). It passes through air, water and plants and stops on anything else.
namespace {

constexpr float FallDelay = 0.1f;            // seconds before it lets go (2 ticks in Minecraft)
constexpr float FallGravity = 20.0f;         // blocks per second per second
constexpr std::size_t MaximumFalling = 24;   // more than this vanish at once

struct FallingStalactite {
    int x{0};
    int z{0};
    int topY{0};                  // the cell at the top of the column now
    int startTipY{0};             // where the tip was when it let go
    std::vector<Block> cells;     // from the top cell down to the tip
    float delay{FallDelay};
    float velocity{0.0f};
    float pending{0.0f};          // distance fallen that has not become a step yet
    StalactiteImpact impact;
};

std::vector<FallingStalactite>& fallingStalactites() {
    static std::vector<FallingStalactite> list;
    return list;
}

// Without the landing event nobody would hear about the landing: then stalactites vanish at once.
bool stalactitesFall() { return static_cast<bool>(dripstoneEvents().onStalactiteFall); }

bool stalactiteIsFalling(int x, int y, int z) {
    for (const FallingStalactite& fall : fallingStalactites()) {
        if (fall.x == x && fall.z == z && y <= fall.topY
            && y > fall.topY - static_cast<int>(fall.cells.size())) {
            return true;
        }
    }
    return false;
}

bool startStalactiteFall(World& world, int x, int topY, int z, int length) {
    std::vector<FallingStalactite>& list = fallingStalactites();
    if (length <= 0) return false;
    if (stalactiteIsFalling(x, topY, z)) return true;
    if (list.size() >= MaximumFalling) return false;
    FallingStalactite fall;
    fall.x = x;
    fall.z = z;
    fall.topY = topY;
    fall.startTipY = topY - length + 1;
    for (int i = 0; i < length; ++i) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, topY - i, z, block) || !dripIsStalactite(block)) return false;
        fall.cells.push_back(block);
    }
    list.push_back(std::move(fall));
    return true;
}

// A stalactite with nothing above it (found by the look around the player): it falls.
void startLooseStalactite(World& world, int x, int topY, int z) {
    int length = 0;
    for (int y = topY; length < 24; --y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !dripIsStalactite(block)) break;
        ++length;
    }
    startStalactiteFall(world, x, topY, z, length);
}

bool stalactiteCanFallInto(Block block) {
    return block == Block::Air || isAnyWater(block) || (isPlantBlock(block) && !isPointedDripstone(block));
}

// The column breaks: the cells go and the game is told where it landed.
void landStalactite(World& world, const FallingStalactite& fall, int landingY) {
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    for (int i = 0; i < length; ++i) {
        Block block = Block::Air;
        if (world.tryGetBlockAtWorld(fall.x, fall.topY - i, fall.z, block) && dripIsStalactite(block)) {
            world.setBlockAtWorld(fall.x, fall.topY - i, fall.z, Block::Air);
        }
    }
    const DripstoneEvents& events = dripstoneEvents();
    if (events.onStalactiteFall) events.onStalactiteFall(fall.x, fall.z, fall.topY, tipY, landingY, length);
}

void touchStalactite(FallingStalactite& fall) {
    const DripstoneEvents& events = dripstoneEvents();
    if (!events.onStalactiteTouch) return;
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    events.onStalactiteTouch(fall.x, fall.topY, tipY, fall.z, static_cast<float>(fall.startTipY - tipY),
                             length, fall.impact);
}

// One cell down: 1 = moved, 0 = landed (the column is gone), -1 = the chunk under it is not loaded.
int stepStalactiteDown(World& world, FallingStalactite& fall) {
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    Block top = Block::Air;
    Block below = Block::Air;
    if (!world.tryGetBlockAtWorld(fall.x, fall.topY, fall.z, top)
        || !world.tryGetBlockAtWorld(fall.x, tipY - 1, fall.z, below)) {
        return -1;
    }
    if (!dripIsStalactite(top)) {   // somebody broke part of it while it fell
        landStalactite(world, fall, tipY - 1);
        return 0;
    }
    if (!stalactiteCanFallInto(below)) {
        landStalactite(world, fall, tipY - 1);
        return 0;
    }
    for (int i = length - 1; i >= 0; --i) {   // from the tip up, so that nothing is overwritten
        world.setBlockAtWorld(fall.x, fall.topY - 1 - i, fall.z, fall.cells[static_cast<std::size_t>(i)]);
    }
    world.setBlockAtWorld(fall.x, fall.topY, fall.z, Block::Air);
    --fall.topY;
    return 1;
}

void stepFallingStalactites(World& world, float deltaTime) {
    std::vector<FallingStalactite>& list = fallingStalactites();
    for (std::size_t index = 0; index < list.size();) {
        FallingStalactite& fall = list[index];
        bool landed = false;
        if (fall.delay > 0.0f) {
            fall.delay -= deltaTime;
        } else {
            fall.velocity += FallGravity * deltaTime;
            fall.pending += fall.velocity * deltaTime;
            while (fall.pending >= 1.0f && !landed) {
                fall.pending -= 1.0f;
                const int result = stepStalactiteDown(world, fall);
                if (result == 0) {
                    landed = true;
                } else if (result < 0) {
                    fall.pending = 0.0f;
                    break;
                } else {
                    touchStalactite(fall);
                }
            }
        }
        if (landed) list.erase(list.begin() + static_cast<std::ptrdiff_t>(index));
        else ++index;
    }
}

}  // namespace

'''

GROWTH_OLD = '''                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(x, y + 1, z, above) && !dripIsStalactite(above)
                    && unit() < GrowthChancePerSecond * GrowthSpeed * DripStepSeconds) {
                    dripTryGrow(world, x, y, z, block, unit);
                }
'''

GROWTH_NEW = '''                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(x, y + 1, z, above) && !dripIsStalactite(above)) {
                    if (above == Block::Air && stalactitesFall() && !stalactiteIsFalling(x, y, z)) {
                        startLooseStalactite(world, x, y, z);   // DRIPSTONE_FALLING: nothing holds it
                        continue;
                    }
                    if (unit() < GrowthChancePerSecond * GrowthSpeed * DripStepSeconds) {
                        dripTryGrow(world, x, y, z, block, unit);
                    }
                }
'''

UPDATE_OLD = '''void DripstoneManager::update(World& world, int centerX, int centerY, int centerZ, float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
'''

UPDATE_NEW = UPDATE_OLD + '''    stepFallingStalactites(world, std::min(deltaTime, 0.1f));   // DRIPSTONE_FALLING
'''

MAIN_OLD = '''        // The tip falls from its cell down to the landing block: it hurts whoever is in the way.
        bool hit = false;
        for (int y = tipY; y > landingY && !hit; --y) hit = player.intersectsBlock(x, y, z);
        if (!hit) return;
        const float headY = player.position().y + Player::Height;
        const float fallDistance = std::max(0.0f, static_cast<float>(tipY) - headY);
        const int damage = stalactiteDamage(length, fallDistance);
        if (damage > 0 && survival.damage(static_cast<float>(damage), inventory)) {
            soundManager.playGlobalSound(MobSound::PlayerHurt);
        }
    };
'''

MAIN_NEW = '''        // DRIPSTONE_FALLING: it has landed. The pieces break into items, one per cell.
        (void)tipY;
        for (int i = 0; i < length; ++i) {
            droppedItems.spawn(Block::PointedDripstoneUpTip,
                               Vec3{static_cast<float>(x) + 0.5f,
                                    static_cast<float>(landingY) + 1.3f + 0.15f * static_cast<float>(i),
                                    static_cast<float>(z) + 0.5f});
        }
    };
    // While a stalactite falls it hurts whatever it touches, once each: the player and the mobs.
    dripstoneEvents().onStalactiteTouch = [&](int x, int topY, int tipY, int z, float fallDistance,
                                              int length, StalactiteImpact& impact) {
        const int damage = stalactiteDamage(length, fallDistance);
        if (damage <= 0) return;
        if (!impact.playerHit) {
            for (int y = tipY; y <= topY && !impact.playerHit; ++y) {
                impact.playerHit = player.intersectsBlock(x, y, z);
            }
            if (impact.playerHit && survival.damage(static_cast<float>(damage), inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
            }
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->dying || entity->dead) continue;
            if (std::find(impact.hitEntities.begin(), impact.hitEntities.end(), entity.get())
                != impact.hitEntities.end()) {
                continue;
            }
            const float half = entity->width * 0.5f;
            const bool inColumn = entity->position.x + half > static_cast<float>(x) + 0.3f
                && entity->position.x - half < static_cast<float>(x) + 0.7f
                && entity->position.z + half > static_cast<float>(z) + 0.3f
                && entity->position.z - half < static_cast<float>(z) + 0.7f
                && entity->position.y < static_cast<float>(topY) + 1.0f
                && entity->position.y + entity->height > static_cast<float>(tipY);
            if (!inColumn) continue;
            impact.hitEntities.push_back(entity.get());
            entity->hurt(static_cast<float>(damage), {0.0f, 2.0f, 0.0f});
        }
    };
'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label, failures):
        count = self.text.count(old)
        if count != 1:
            failures.append("%s: anchor '%s' found %d times (expected exactly 1)"
                            % (self.path.name, label, count))
            return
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

    hpp_path = find("BlockInteraction.hpp", "DripstoneManager")
    cpp_path = find("BlockInteraction.cpp", "DripstoneManager")
    main_path = find("main.cpp", "onStalactiteFall")
    for label, path in (("BlockInteraction.hpp (with DripstoneManager)", hpp_path),
                        ("BlockInteraction.cpp (with DripstoneManager)", cpp_path)):
        if path is None:
            print("ERROR: %s not found - run apply_dripstone_interaction.py first, from the project root"
                  % label)
            return 1
    if main_path is None:
        print("ERROR: main.cpp with the dripstone wiring (onStalactiteFall) not found - "
              "run apply_dripstone_wiring.py first")
        return 1
    targets = [hpp_path, cpp_path, main_path]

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

    hpp, cpp, game = Patch(hpp_path), Patch(cpp_path), Patch(main_path)
    if MARK in cpp.text:
        print("Already applied, nothing to do.")
        return 0

    failures = []
    hpp.replace("struct DripstoneEvents {\n", HPP_IMPACT + "struct DripstoneEvents {\n",
                "DripstoneEvents struct", failures)
    hpp.replace("    std::function<void(int x, int y, int z)> onGrow;\n};\n", HPP_EVENT, "onGrow event", failures)
    cpp.replace("// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it\n",
                DECLARATIONS
                + "// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it\n",
                "announceStalactiteFall comment", failures)
    cpp.replace("void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {\n",
                FALLING_BRANCH, "clearDripstoneColumn", failures)
    cpp.replace("void DripstoneManager::scan(World& world, int centerX, int centerY, int centerZ,\n",
                FALLING_CODE + "void DripstoneManager::scan(World& world, int centerX, int centerY, int centerZ,\n",
                "DripstoneManager::scan", failures)
    cpp.replace(GROWTH_OLD, GROWTH_NEW, "growth check in scan", failures)
    cpp.replace(UPDATE_OLD, UPDATE_NEW, "DripstoneManager::update", failures)
    game.replace(MAIN_OLD, MAIN_NEW, "onStalactiteFall callback in main.cpp", failures)
    if failures:
        print("ERROR: these anchors do not match your files:\n    - " + "\n    - ".join(failures)
              + "\nNothing was written. Send me the output of:\n"
                "  grep -n -A16 \"onStalactiteFall\" src/main.cpp\n"
                "  grep -n -B2 -A14 \"void clearDripstoneColumn\\|DripstoneManager::update\" src/BlockInteraction.cpp")
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (hpp, cpp, game):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in cpp_path.read_text(encoding="utf-8")
          and "onStalactiteTouch" in main_path.read_text(encoding="utf-8")
          and "StalactiteImpact" in hpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Falling stalactites applied. Rebuild; break the rock a stalactite hangs from and watch it fall.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
