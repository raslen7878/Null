#!/usr/bin/env python3
"""REDSTONE_BONE_MEAL: bone meal fertilises (by hand and from a dispenser).

Run from the project root:   python3 apply_bone_meal.py [--dry-run]
  - wheat / carrot / potato / beetroot : grow 2..4 stages at once
  - a grass block with free air above  : short grass sprouts around it (radius 3)
  - anything else                      : nothing happens, the item is kept
Saplings are NOT handled: the project has no tree-growing code yet.
Changes: BlockInteraction.hpp/.cpp (new applyBoneMeal + a branch in useFarmingItem) and,
if the dispenser-items patch is there, main.cpp (a dispenser fertilises the block in front).
Backups: *.before_bone_meal. Nothing is written unless every required anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_BONE_MEAL"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    for base in ("src", "."):
        p = Path(base) / name
        if p.is_file():
            return p
    hits = list(Path(".").rglob(name))
    hits = [h for h in hits if ".before" not in h.name]
    if len(hits) == 1:
        return hits[0]
    return None


hpp = find("BlockInteraction.hpp")
cpp = find("BlockInteraction.cpp")
if not hpp or not cpp:
    die("BlockInteraction.hpp/.cpp not found. Run from the project root.")
main = find("main.cpp")

hpp_t = hpp.read_text(encoding="utf-8")
cpp_t = cpp.read_text(encoding="utf-8")
if MARK in cpp_t:
    print(f"{MARK}: already applied.")
    sys.exit(0)

# ---- header -------------------------------------------------------------
H_ANCHOR = "bool harvestSweetBerryBush(World& world, DroppedItems& droppedItems,"
if hpp_t.count(H_ANCHOR) != 1:
    die("anchor for the declaration not found in BlockInteraction.hpp.")
H_CODE = ("// REDSTONE_BONE_MEAL: fertilises the block at (x,y,z). True if something happened.\n"
          "bool applyBoneMeal(World& world, int x, int y, int z);\n")
new_hpp = hpp_t.replace(H_ANCHOR, H_CODE + H_ANCHOR, 1)

# ---- cpp: the function --------------------------------------------------
C_ANCHOR = "bool harvestSweetBerryBush(World& world, DroppedItems& droppedItems,\n"
if cpp_t.count(C_ANCHOR) != 1:
    die("anchor 'bool harvestSweetBerryBush(' not found in BlockInteraction.cpp.")
FUNC = r'''// REDSTONE_BONE_MEAL
bool applyBoneMeal(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block)) return false;
    if (isCropBlock(block)) {
        const bool beet = block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3;
        const int maxStage = beet ? 3 : 7;
        const int stage = cropGrowthStage(block);
        if (stage < 0 || stage >= maxStage) return false;
        const int grow = 2 + (randomDrop(2) ? 1 : 0) + (randomDrop(2) ? 1 : 0);
        return world.setBlockAtWorld(x, y, z, withCropGrowthStage(
            block, std::min(maxStage, stage + grow)));
    }
    if (block != Block::Grass) return false;
    Block above = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + 1, z, above) || above != Block::Air) return false;
    static unsigned state = 2463534242u;
    auto next = [&](int n) {
        state ^= state << 13; state ^= state >> 17; state ^= state << 5;
        return static_cast<int>(state % static_cast<unsigned>(n));
    };
    for (int attempt = 0; attempt < 14; ++attempt) {
        const int px = x + next(7) - 3;
        const int pz = z + next(7) - 3;
        for (int dy = 1; dy >= -1; --dy) {
            const int py = y + dy;
            Block soil = Block::Air;
            Block free = Block::Air;
            if (py < 0 || py + 1 >= Chunk::Height) continue;
            if (!world.tryGetBlockAtWorld(px, py, pz, soil) || soil != Block::Grass) continue;
            if (!world.tryGetBlockAtWorld(px, py + 1, pz, free) || free != Block::Air) continue;
            world.setBlockAtWorld(px, py + 1, pz, Block::ShortGrass);
            break;
        }
    }
    return true;
}

'''
new_cpp = cpp_t.replace(C_ANCHOR, FUNC + C_ANCHOR, 1)

# ---- cpp: by hand -------------------------------------------------------
P_ANCHOR = ("    if (stack.isTool() && isHoe(stack.tool)\n"
            "        && hit.face == BlockFace::Top\n")
if new_cpp.count(P_ANCHOR) != 1:
    die("anchor for the hand branch not found in useFarmingItem.")
P_CODE = '''    if (stack.isCraftItem() && stack.craftItem == CraftItem::BoneMeal) {   // REDSTONE_BONE_MEAL
        if (!applyBoneMeal(world, hit.block.x, hit.block.y, hit.block.z)) return false;
        inventory.remove(toolSlot, 1);
        return true;
    }

'''
new_cpp = new_cpp.replace(P_ANCHOR, P_CODE + P_ANCHOR, 1)

# ---- main.cpp: dispenser (optional) -------------------------------------
new_main = None
D_ANCHOR = "                    } else if (source.craftItem == CraftItem::Snowball) {"
if main:
    mt = main.read_text(encoding="utf-8")
    if MARK not in mt and mt.count(D_ANCHOR) == 1:
        D_CODE = ("                    } else if (frontKnown && source.craftItem == CraftItem::BoneMeal\n"
                  "                               && applyBoneMeal(world, front.x, front.y, front.z)) {   // REDSTONE_BONE_MEAL\n"
                  "                        if (--source.count <= 0) source = ItemStack{};\n"
                  "                        handled = true;\n")
        new_main = mt.replace(D_ANCHOR, D_CODE + D_ANCHOR, 1)

if DRY:
    print(f"{MARK}: would patch {hpp}, {cpp}" + (f" and {main}" if new_main else
          " (main.cpp: dispenser-items block not found, dispenser part skipped)"))
    sys.exit(0)


def save(p, new):
    bk = p.with_name(p.name + ".before_bone_meal")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(new, encoding="utf-8")


save(hpp, new_hpp)
save(cpp, new_cpp)
if new_main:
    save(main, new_main)
else:
    print("note: main.cpp not patched (dispenser part). Hand use still works.")
print(f"{MARK}: done. Now run cbuild.")
