#!/usr/bin/env python3
"""Fancy leaves like Minecraft: faces between two leaf blocks are drawn (one quad per shared
plane), so the holes in leaf textures show more leaves behind them instead of the sky.
Also turns off the dark hole-filling from apply_leaves_sky.py if it was applied.
Run from the project root. Backups: <file>.before_fancy_leaves"""
import os, shutil

def backup(p):
    if not os.path.exists(p + ".before_fancy_leaves"):
        shutil.copyfile(p, p + ".before_fancy_leaves")

# ------------------------------------------------------------------ Chunk.hpp
path = "src/Chunk.hpp"
text = open(path, encoding="utf-8").read()
old = ("                            || isBedBlock(neighbor)\n"
       "                            || (neighbor == Block::Glass && block != Block::Glass)\n")
new = ("                            || isBedBlock(neighbor)\n"
       "                            // FANCY_LEAVES: draw one quad on each plane shared by two\n"
       "                            // leaf blocks (the one facing -X, -Y or -Z).\n"
       "                            || (isLeavesBlock(block) && isLeavesBlock(neighbor)\n"
       "                                && directions[face][0] + directions[face][1]\n"
       "                                       + directions[face][2] < 0)\n"
       "                            || (neighbor == Block::Glass && block != Block::Glass)\n")
if "FANCY_LEAVES" in text:
    print("Chunk.hpp already patched")
else:
    assert text.count(old) == 1, "anchor not found (or not unique) in Chunk.hpp"
    backup(path)
    open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    print("patched", path)

# ------------------------------------------------------------------ main.cpp (optional)
path = "src/main.cpp"
if os.path.exists(path):
    text = open(path, encoding="utf-8").read()
    start = text.find("    // LEAF_HOLES:")
    if start >= 0:
        end = text.index("        texel = cherry ?", start)
        end = text.index("    }\n", end) + len("    }\n")
        backup(path)
        text = text[:start] + "    if (texel.a < 0.5) discard;\n" + text[end:]
        open(path, "w", encoding="utf-8").write(text)
        print("main.cpp: removed the dark hole-filling (holes now show leaves behind)")
print("OK")
