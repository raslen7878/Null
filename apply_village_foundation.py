#!/usr/bin/env python3
"""VILLAGE_FOUNDATION: no empty space under village houses.  Run after apply_village_terrain.py."""
from pathlib import Path

P = Path(__file__).resolve().parent / "src/World.cpp"
text = P.read_text(encoding="utf-8")


def edit(old, new):
    global text
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: World.cpp: expected once: {old!r}. Nothing written.")
    text = text.replace(old, new)


if "VILLAGE_FOUNDATION" in text:
    raise SystemExit("already applied")

# 1. Like Java's legacy pieces, template air never digs into the ground.
edit("                if (block == structures::IgnoreBlock)\n                    continue;\n"
     "                if (bottomLayer < 0 &&",
     "                if (block == structures::IgnoreBlock)\n                    continue;\n"
     "                if (block == Block::Air && villageColumn && layer < v.embed) // VILLAGE_FOUNDATION\n"
     "                    continue;\n"
     "                if (bottomLayer < 0 &&")
# 2. Caves and hollows under the houses are filled.
edit("            if (level != ground) {\n",
     "            if (distance <= 1) { // VILLAGE_FOUNDATION: down to the first solid block\n"
     "                for (int y = std::min(level, ground) - 1; y >= std::max(1, level - 24); --y) {\n"
     "                    const Block here = chunk.get(localX, y, localZ);\n"
     "                    if (here != Block::Air && here != Block::Water)\n"
     "                        break;\n"
     "                    chunk.set(localX, y, localZ, under == Block::Air ? Block::Dirt : under);\n"
     "                }\n"
     "            }\n"
     "            if (level != ground) {\n")
P.write_text(text, encoding="utf-8")
print("VILLAGE_FOUNDATION applied")
