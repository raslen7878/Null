#!/usr/bin/env python3
"""BARS_COLLISION: the player collides with the post and the arms of iron bars, not with the
whole cell. (The iron chain needs nothing here: it already goes through partialBlockBox.)

Run from the project root (the folder that contains src/), or pass the root as argument.
Patches src/Player.cpp. Backup: src/Player.cpp.before_bars_collision
Needs apply_chain_bars_hitbox.py first (ironBarsConnections / ironBarsBoxes in DoorShape.hpp).
"""
import shutil
import sys
from pathlib import Path

MARK = "BARS_COLLISION"
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
player_path = root / "src" / "Player.cpp"
shape_path = root / "src" / "DoorShape.hpp"
if not player_path.exists() or not shape_path.exists():
    sys.exit("run this in the project root (src/Player.cpp and src/DoorShape.hpp must exist)")
if "ironBarsBoxes" not in shape_path.read_text(encoding="utf-8"):
    sys.exit("DoorShape.hpp has no ironBarsBoxes: run apply_chain_bars_hitbox.py first")

text = player_path.read_text(encoding="utf-8")
if MARK in text:
    sys.exit("already applied")
failures = []


def rep(old, new, label):
    global text
    if text.count(old) != 1:
        failures.append(f"{label}: anchor found {text.count(old)} times (expected 1)")
        return
    text = text.replace(old, new)


rep("""bool boardBoxAt(const World& world, int x, int y, int z, SolidBox& box) {
    Block block = Block::Air;
    BlockBox local{};
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !partialBlockBox(block, local)) return false;
    box = {static_cast<float>(x) + local.minX, static_cast<float>(x) + local.maxX,
           static_cast<float>(y) + local.minY, static_cast<float>(y) + local.maxY,
           static_cast<float>(z) + local.minZ, static_cast<float>(z) + local.maxZ};
    return true;
}
""", """// BARS_COLLISION: how many boxes fill the cell (0 = the cell is not a partial block). A door,
// a trapdoor and a chain have one; iron bars have a post plus one arm per neighbour they join.
int boardBoxesAt(const World& world, int x, int y, int z, SolidBox out[5]) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block)) return 0;
    BlockBox local[5];
    int count = 0;
    if (block == Block::IronBars) {
        const int connections = ironBarsConnections([&](int dx, int dz) {
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(x + dx, y, z + dz, neighbour)) neighbour = Block::Air;
            return neighbour;
        });
        count = ironBarsBoxes(connections, local);
    } else if (partialBlockBox(block, local[0])) {
        count = 1;
    }
    for (int index = 0; index < count; ++index) {
        out[index] = {static_cast<float>(x) + local[index].minX, static_cast<float>(x) + local[index].maxX,
                      static_cast<float>(y) + local[index].minY, static_cast<float>(y) + local[index].maxY,
                      static_cast<float>(z) + local[index].minZ, static_cast<float>(z) + local[index].maxZ};
    }
    return count;
}
""", "boardBoxAt")

rep("""    SolidBox ignored{};
    return !boardBoxAt(world, x, y, z, ignored);
""", """    SolidBox ignored[5];
    return boardBoxesAt(world, x, y, z, ignored) == 0;
""", "isFullSolid")

rep("""                SolidBox box{};
                if (boardBoxAt(world, x, y, z, box)
                    && boxOverlapsPlayer(box, feet, halfWidth, height)) {
                    return true;
                }
""", """                SolidBox boxes[5];
                const int boxCount = boardBoxesAt(world, x, y, z, boxes);
                for (int index = 0; index < boxCount; ++index) {
                    if (boxOverlapsPlayer(boxes[index], feet, halfWidth, height)) return true;
                }
""", "touchesDoorBoard")

rep("""                    SolidBox box{};
                    if (!boardBoxAt(world, x, y, z, box)
                        || !boxOverlapsPlayer(box, candidate, halfWidth, height)) {
                        continue;
                    }
                    const float edge = falling ? box.maxY : box.minY - height;
                    best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                    found = true;
""", """                    SolidBox boxes[5];
                    const int boxCount = boardBoxesAt(world, x, y, z, boxes);
                    for (int index = 0; index < boxCount; ++index) {
                        if (!boxOverlapsPlayer(boxes[index], candidate, halfWidth, height)) continue;
                        const float edge = falling ? boxes[index].maxY : boxes[index].minY - height;
                        best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                        found = true;
                    }
""", "verticalRestingY")

if failures:
    print("Nothing was written. These anchors do not match your current Player.cpp:\n")
    print("\n".join(failures))
    sys.exit(1)

shutil.copy2(player_path, str(player_path) + ".before_bars_collision")
player_path.write_text(text, encoding="utf-8")
print("patched", player_path)
print(MARK, "done")
