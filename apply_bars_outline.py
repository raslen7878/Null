#!/usr/bin/env python3
"""BARS_OUTLINE: the white selection frame of iron bars follows the post and the arms.

Run from the project root (the folder that contains src/), or pass the root as argument.
Patches src/main.cpp. Backup: src/main.cpp.before_bars_outline
Needs apply_chain_bars_hitbox.py first (it adds ironBarsConnections / ironBarsBoxes to
DoorShape.hpp). The chain outline needs no patch: it uses partialBlockBox.
"""
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
main_path = root / "src" / "main.cpp"
shape_path = root / "src" / "DoorShape.hpp"
if not main_path.exists() or not shape_path.exists():
    sys.exit("run this in the project root (src/main.cpp and src/DoorShape.hpp must exist)")
if "ironBarsBoxes" not in shape_path.read_text(encoding="utf-8"):
    sys.exit("DoorShape.hpp has no ironBarsBoxes: run apply_chain_bars_hitbox.py first")

text = main_path.read_text(encoding="utf-8")
if "BARS_OUTLINE" in text:
    sys.exit("already applied")

old = "                if (partialBlockBox(target.blockType, partialBox)) {\n"
if text.count(old) != 1:
    sys.exit(f"anchor found {text.count(old)} times (expected 1) - nothing written.\n"
             "Send me the lines around 'partialBlockBox(target.blockType' in src/main.cpp.")

new = """                if (target.blockType == Block::IronBars) {   // BARS_OUTLINE
                    // One frame per part of the bars: the post and every arm.
                    const int barConnections = ironBarsConnections([&](int dx, int dz) {
                        Block neighbour = Block::Air;
                        if (!world.tryGetBlockAtWorld(target.block.x + dx, target.block.y,
                                                      target.block.z + dz, neighbour)) {
                            neighbour = Block::Air;
                        }
                        return neighbour;
                    });
                    BlockBox barBoxes[5];
                    const int barBoxCount = ironBarsBoxes(barConnections, barBoxes);
                    for (int barIndex = 0; barIndex < barBoxCount; ++barIndex) {
                        outline.drawBox(target.block, projection, view,
                                        {barBoxes[barIndex].minX, barBoxes[barIndex].minY,
                                         barBoxes[barIndex].minZ},
                                        {barBoxes[barIndex].maxX, barBoxes[barIndex].maxY,
                                         barBoxes[barIndex].maxZ});
                    }
                } else if (partialBlockBox(target.blockType, partialBox)) {
"""
shutil.copy2(main_path, str(main_path) + ".before_bars_outline")
main_path.write_text(text.replace(old, new), encoding="utf-8")
print("patched", main_path)
print("BARS_OUTLINE done")
