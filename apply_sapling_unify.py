#!/usr/bin/env python3
"""REDSTONE_SAPLING_UNIFY: one sapling-growth system instead of two.

Your BlockInteraction.cpp had two: the original growSapling(world,x,y,z,sapling) (a plain
square tree) and the one from apply_sapling_growth.py (real tree shapes). This script keeps
the original's name and every place that calls it, but puts the better shapes inside it:
  - removes the duplicate block REDSTONE_SAPLING_GROWTH (the 4-argument growSapling)
  - removes the duplicate once-a-second growth loop that block added to updateFarming
  - the old growSapling is replaced by the new one: it still needs good soil (grass, dirt,
    podzol, moss...) and the 2x2 rule for dark oak / pale oak; oak, birch, spruce and cherry
    get their own shapes
  - the bone meal code of apply_bone_meal.py now uses the old helpers (isSapling, randomPercent)
Run from the project root:   python3 apply_sapling_unify.py [--dry-run]
Backup: BlockInteraction.cpp.before_sapling_unify. Writes nothing if an anchor is missing.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_SAPLING_UNIFY"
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


def brace_end(src, start):
    brace = src.find("{", start)
    depth = 0
    for i in range(brace, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    die("unbalanced braces.")


# 1. my duplicate block ------------------------------------------------------------
S1 = "// REDSTONE_SAPLING_GROWTH\nnamespace {\n"
E1 = "}  // namespace\n\n"
a = text.find(S1)
if a < 0:
    die("the REDSTONE_SAPLING_GROWTH block (apply_sapling_growth.py) was not found.")
b = text.find(E1, a)
if b < 0:
    die("end of the REDSTONE_SAPLING_GROWTH block not found.")
new = text[:a] + text[b + len(E1):]

# 2. my duplicate natural-growth loop -------------------------------------------
S2 = "    // REDSTONE_SAPLING_GROWTH: a sapling turns into a tree after a few minutes.\n"
E2 = "    // Sweet berry bushes grow on natural soil, independently from farmland hydration.\n"
a = new.find(S2)
b = new.find(E2)
if a < 0 or b < 0 or b < a:
    die("the duplicate growth loop in updateFarming was not found.")
new = new[:a] + new[b:]

# 3. bone meal branch ---------------------------------------------------------------
OLD_BONE = ("    if (isSaplingBlock(block)) {   // REDSTONE_SAPLING_GROWTH\n"
            "        if (treeRand(100) < 45) growSapling(world, x, y, z);\n"
            "        return true;\n"
            "    }\n")
NEW_BONE = ("    if (isSapling(block)) {   // REDSTONE_SAPLING_UNIFY\n"
            "        if (randomPercent(45)) growSapling(world, x, y, z, block);\n"
            "        return true;\n"
            "    }\n")
if new.count(OLD_BONE) != 1:
    die("the bone meal sapling branch was not found (is apply_bone_meal.py applied?).")
new = new.replace(OLD_BONE, NEW_BONE, 1)

# 4. replace the original growSapling ------------------------------------------------
SIG = "bool growSapling(World& world, int x, int y, int z, Block sapling) {"
if new.count(SIG) != 1:
    die("the original growSapling(world,x,y,z,sapling) was not found exactly once.")
start = new.find(SIG)
comment = "// Dark oak and pale oak require the 2x2 sapling arrangement used by Minecraft.\n"
if new[:start].endswith(comment):
    start -= len(comment)
end = brace_end(new, new.find(SIG))
if "canGrowOn(" not in new:
    die("canGrowOn helper not found.")

FUNC = r'''// REDSTONE_SAPLING_UNIFY: real tree shapes. Dark oak and pale oak require the 2x2 sapling
// arrangement used by Minecraft.
unsigned treeRandomState = 88172645u;
int treeRand(int n) {
    treeRandomState ^= treeRandomState << 13;
    treeRandomState ^= treeRandomState >> 17;
    treeRandomState ^= treeRandomState << 5;
    return static_cast<int>(treeRandomState % static_cast<unsigned>(n));
}

// Free for a trunk or for leaves: nothing there, a small plant, or a sapling.
bool treeCellFree(Block b) {
    return b == Block::Air || isSapling(b) || b == Block::ShortGrass
        || b == Block::TallGrass || b == Block::Snow;
}

struct TreeCell { int x, y, z; };

bool growSapling(World& world, int x, int y, int z, Block sapling) {
    if (!isSapling(sapling)) return false;
    const bool big = sapling == Block::DarkOakSapling || sapling == Block::PaleOakSapling;
    const Block log = saplingLog(sapling);
    const Block leaves = saplingLeaves(sapling);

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

    Block soil = Block::Air;
    if (!world.tryGetBlockAtWorld(columns[0].x, y - 1, columns[0].z, soil) || !canGrowOn(soil)) {
        return false;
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
            if (!treeCellFree(b) && !isLeavesBlock(b)) return false;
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
        for (int yy = y; yy <= top; ++yy) {
            if (!world.setBlockAtWorld(column.x, yy, column.z, log)) return false;
        }
    }
    return true;
}'''
new = new[:start] + FUNC + new[end:]

for h in ("<vector>", "<cstdlib>", "<algorithm>"):
    if f"#include {h}" not in new:
        i = new.find("#include")
        new = new[:i] + f"#include {h}\n" + new[i:]

if DRY:
    print(f"{MARK}: would patch {cpp}.")
    sys.exit(0)
bk = cpp.with_name(cpp.name + ".before_sapling_unify")
if not bk.exists():
    bk.write_bytes(cpp.read_bytes())
cpp.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
