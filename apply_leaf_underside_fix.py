#!/usr/bin/env python3
"""LEAF_UNDERSIDE: blocks that touch leaves or leaf litter did not draw the face that faces them, so through the
holes of the leaf / leaf litter picture you saw the inside of the ground (see-through, dark or sky).
Now the block draws that face. Changes src/Chunk.hpp only (one condition). Run from the project root:
    python3 apply_leaf_underside_fix.py [--dry-run]       then  cbuild   (touch src/Chunk.cpp if it does not rebuild)
Idempotent (marker LEAF_UNDERSIDE), backup src/Chunk.hpp.before_leaf_underside."""
import shutil, sys
from pathlib import Path

MARK = "LEAF_UNDERSIDE"
dry = "--dry-run" in sys.argv
p = Path("src/Chunk.hpp")
if not p.exists():
    sys.exit(f"{MARK}: src/Chunk.hpp not found - run from the project root. Nothing changed.")
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied. Nothing changed.")
old = """                            || (isMangroveRootsBlock(neighbor) && block != neighbor)   // MANGROVE_WOOD
                            || (isThinGroundCover(neighbor)
                                && face != static_cast<int>(BlockFace::Top))) {
"""
new = """                            || (isMangroveRootsBlock(neighbor) && block != neighbor)   // MANGROVE_WOOD
                            // LEAF_UNDERSIDE: leaves and leaf litter have holes in their picture, so the
                            // block they touch must draw the face that looks at them.
                            || (isLeavesBlock(neighbor) && !isLeavesBlock(block))
                            || (isThinGroundCover(neighbor)
                                && (face != static_cast<int>(BlockFace::Top)
                                    || neighbor == Block::LeafLitter))) {
"""
if t.count(old) != 1:
    sys.exit(f"{MARK}: anchor (the regular-block face condition) not found exactly once. Nothing changed.")
if dry:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy(p, "src/Chunk.hpp.before_leaf_underside")
p.write_text(t.replace(old, new), encoding="utf-8")
print(f"{MARK}: applied. Backup src/Chunk.hpp.before_leaf_underside. Now: cbuild")
