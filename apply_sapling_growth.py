#!/usr/bin/env python3
"""REDSTONE_SAPLING_GROWTH: saplings grow into trees.

Run from the project root:   python3 apply_sapling_growth.py [--dry-run]
  - oak, birch, spruce, cherry : one sapling -> a tree
  - dark oak, pale oak         : four saplings in a 2x2 square -> a thick tree (like Minecraft)
  - a sapling grows by itself after a few minutes (checked once a second near the player,
    like the crops), and bone meal grows it with a 45% chance (only if apply_bone_meal.py
    was applied; otherwise that part is skipped and said so)
  - a tree needs free room for its trunk (air, plants or leaves); if it is blocked the sapling stays
Changes only BlockInteraction.cpp. Backup: BlockInteraction.cpp.before_sapling_growth.
Jungle / acacia saplings do not exist yet; they come in the next step.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_SAPLING_GROWTH"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    for base in ("src", "."):
        p = Path(base) / name
        if p.is_file():
            return p
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name]
    return hits[0] if len(hits) == 1 else None


cpp = find("BlockInteraction.cpp")
if not cpp:
    die("BlockInteraction.cpp not found. Run from the project root.")
text = cpp.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)

FUNC = r'''// REDSTONE_SAPLING_GROWTH
namespace {
unsigned treeRandomState = 88172645u;
int treeRand(int n) {
    treeRandomState ^= treeRandomState << 13;
    treeRandomState ^= treeRandomState >> 17;
    treeRandomState ^= treeRandomState << 5;
    return static_cast<int>(treeRandomState % static_cast<unsigned>(n));
}

bool isSaplingBlock(Block b) {
    return b >= Block::OakSapling && b <= Block::PaleOakSapling;
}

bool isTreeLeaves(Block b) {
    return b == Block::Leaves || b == Block::JungleLeaves || b == Block::AcaciaLeaves
        || b == Block::SpruceLeaves || b == Block::BirchLeaves || b == Block::CherryLeaves
        || b == Block::DarkOakLeaves || b == Block::PaleOakLeaves || b == Block::MangroveLeaves;
}

// Free for a trunk or for leaves: nothing there, a small plant, or (for a trunk) leaves.
bool treeCellFree(Block b) {
    return b == Block::Air || isSaplingBlock(b) || b == Block::ShortGrass
        || b == Block::TallGrass || b == Block::Snow;
}

struct TreeCell { int x, y, z; };

bool growSapling(World& world, int x, int y, int z) {
    Block sapling = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, sapling) || !isSaplingBlock(sapling)) return false;

    Block log = Block::Wood;
    Block leaves = Block::Leaves;
    bool big = false;
    switch (sapling) {
    case Block::OakSapling:     log = Block::Wood;      leaves = Block::Leaves;      break;
    case Block::SpruceSapling:  log = Block::SpruceLog; leaves = Block::SpruceLeaves; break;
    case Block::BirchSapling:   log = Block::BirchLog;  leaves = Block::BirchLeaves;  break;
    case Block::CherrySapling:  log = Block::CherryLog; leaves = Block::CherryLeaves; break;
    case Block::DarkOakSapling: log = Block::DarkOakLog; leaves = Block::DarkOakLeaves; big = true; break;
    case Block::PaleOakSapling: log = Block::PaleOakLog; leaves = Block::PaleOakLeaves; big = true; break;
    default: return false;
    }

    // Trunk columns: one, or a 2x2 square of the same sapling that contains this one.
    std::vector<TreeCell> columns;
    float centerX = static_cast<float>(x) + 0.5f;
    float centerZ = static_cast<float>(z) + 0.5f;
    if (big) {
        bool found = false;
        for (int ox = x - 1; ox <= x && !found; ++ox) {
            for (int oz = z - 1; oz <= z && !found; ++oz) {
                bool all = true;
                for (int i = 0; i < 4 && all; ++i) {
                    Block b = Block::Air;
                    all = world.tryGetBlockAtWorld(ox + (i & 1), y, oz + (i >> 1), b) && b == sapling;
                }
                if (!all) continue;
                found = true;
                for (int i = 0; i < 4; ++i) columns.push_back({ox + (i & 1), y, oz + (i >> 1)});
                centerX = static_cast<float>(ox) + 1.0f;
                centerZ = static_cast<float>(oz) + 1.0f;
            }
        }
        if (!found) return false;
    } else {
        columns.push_back({x, y, z});
    }

    int height = 5;
    switch (sapling) {
    case Block::OakSapling:     height = 4 + treeRand(3); break;
    case Block::BirchSapling:   height = 5 + treeRand(3); break;
    case Block::SpruceSapling:  height = 6 + treeRand(4); break;
    case Block::CherrySapling:  height = 5 + treeRand(3); break;
    default:                    height = 6 + treeRand(3); break;
    }
    const int top = y + height - 1;   // the highest trunk cell
    if (top + 3 >= Chunk::Height) return false;

    // The trunk needs room all the way up.
    for (const TreeCell& column : columns) {
        for (int yy = y; yy <= top; ++yy) {
            Block b = Block::Air;
            if (!world.tryGetBlockAtWorld(column.x, yy, column.z, b)) return false;
            if (!treeCellFree(b) && !isTreeLeaves(b)) return false;
        }
    }

    std::vector<TreeCell> leafCells;
    if (big) {
        for (int ly = top - 3; ly <= top + 1; ++ly) {
            const float radius = ly == top + 1 ? 2.2f : ly == top ? 3.2f
                : ly == top - 1 ? 3.6f : ly == top - 2 ? 3.4f : 2.8f;
            for (int px = x - 5; px <= x + 5; ++px) {
                for (int pz = z - 5; pz <= z + 5; ++pz) {
                    const float dx = static_cast<float>(px) + 0.5f - centerX;
                    const float dz = static_cast<float>(pz) + 0.5f - centerZ;
                    const float d2 = dx * dx + dz * dz;
                    if (d2 > radius * radius) continue;
                    const float inner = radius - 0.9f;
                    if (d2 > inner * inner && treeRand(3) == 0) continue;
                    leafCells.push_back({px, ly, pz});
                }
            }
        }
    } else if (sapling == Block::SpruceSapling) {
        for (int ly = top + 1; ly >= y + 2; --ly) {
            const int k = top + 1 - ly;
            const int r = std::min(3, (k + 1) / 2);
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    if (std::abs(dx) + std::abs(dz) > r + (r >= 2 ? 1 : 0)) continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    } else if (sapling == Block::CherrySapling) {
        for (int ly = top - 1; ly <= top + 1; ++ly) {
            const int r = ly == top + 1 ? 2 : 3;
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    if (std::abs(dx) == r && std::abs(dz) == r) continue;
                    if ((std::abs(dx) == r || std::abs(dz) == r) && treeRand(4) == 0) continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    } else {
        for (int ly = top - 2; ly <= top + 1; ++ly) {
            const int r = ly <= top - 1 ? 2 : 1;
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    const bool corner = std::abs(dx) == r && std::abs(dz) == r;
                    if (corner && (ly == top + 1 || treeRand(2) == 0)) continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    }

    for (const TreeCell& cell : leafCells) {
        Block b = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, b) || !treeCellFree(b)) continue;
        world.setBlockAtWorld(cell.x, cell.y, cell.z, leaves);
    }
    for (const TreeCell& column : columns) {
        for (int yy = y; yy <= top; ++yy) world.setBlockAtWorld(column.x, yy, column.z, log);
    }
    return true;
}
}  // namespace

'''

# ---- where the function goes --------------------------------------------
BM = "// REDSTONE_BONE_MEAL\nbool applyBoneMeal("
FALLBACK = "void updateFarming(World& world, int centerX, int centerY, int centerZ,"
if BM in text and text.count(BM) == 1:
    anchor = BM
elif text.count(FALLBACK) == 1:
    anchor = FALLBACK
else:
    die("neither applyBoneMeal nor updateFarming was found in BlockInteraction.cpp.")
new = text.replace(anchor, FUNC + anchor, 1)

# ---- bone meal (optional) -----------------------------------------------
BONE_ANCHOR = "    if (block != Block::Grass) return false;\n    Block above = Block::Air;"
bone_done = False
if BM in text and new.count(BONE_ANCHOR) == 1:
    BONE_CODE = ("    if (isSaplingBlock(block)) {   // REDSTONE_SAPLING_GROWTH\n"
                 "        if (treeRand(100) < 45) growSapling(world, x, y, z);\n"
                 "        return true;\n"
                 "    }\n")
    new = new.replace(BONE_ANCHOR, BONE_CODE + BONE_ANCHOR, 1)
    bone_done = True

# ---- natural growth -----------------------------------------------------
SWEET = "    // Sweet berry bushes grow on natural soil, independently from farmland hydration.\n"
if new.count(SWEET) != 1:
    die("anchor for natural growth (sweet berry comment in updateFarming) not found.")
GROW = '''    // REDSTONE_SAPLING_GROWTH: a sapling turns into a tree after a few minutes.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block plant = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, plant) || !isSaplingBlock(plant)) continue;
                if (randomDrop(240)) growSapling(world, x, y, z);
            }
        }
    }

'''
new = new.replace(SWEET, GROW + SWEET, 1)

if "#include <vector>" not in new:
    i = new.find("#include")
    if i < 0:
        die("no #include to anchor <vector>.")
    new = new[:i] + "#include <vector>\n" + new[i:]
if "#include <cstdlib>" not in new:
    i = new.find("#include")
    new = new[:i] + "#include <cstdlib>\n" + new[i:]

if DRY:
    print(f"{MARK}: would patch {cpp} (bone meal part: {'yes' if bone_done else 'skipped'}).")
    sys.exit(0)
bk = cpp.with_name(cpp.name + ".before_sapling_growth")
if not bk.exists():
    bk.write_bytes(cpp.read_bytes())
cpp.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
if not bone_done:
    print("note: bone meal does not grow saplings yet, because apply_bone_meal.py was not applied. "
          "Apply bone meal first; then restore BlockInteraction.cpp from the .before_sapling_growth "
          "backup and run this script again if you want both.")
