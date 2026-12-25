#!/usr/bin/env python3
"""BARS_CHAIN_HITBOX: thin selection boxes for iron chain and iron bars.

Run from the project root (the folder that contains src/), or pass the root as argument.
Patches src/DoorShape.hpp and src/BlockRaycast.cpp. Backups: <file>.before_bars_chain_hitbox

Run apply_bars_chain_fix.py first (it makes the bars connect to their neighbours, this patch
makes the selection box follow the same shape).
"""
import shutil
import sys
from pathlib import Path

MARK = "BARS_CHAIN_HITBOX"
root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
src = root / "src"
files, failures = {}, []


def get(name):
    if name not in files:
        path = src / name
        if not path.exists():
            sys.exit(f"missing {path}")
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            sys.exit(f"{name}: already patched ({MARK})")
        files[name] = text
    return files[name]


def rep(name, old, new, label):
    text = get(name)
    if text.count(old) != 1:
        failures.append(f"[{name}] {label}: anchor found {text.count(old)} times (expected 1)")
        return
    files[name] = text.replace(old, new)


# ------------------------------------------------------------------ DoorShape.hpp
SHAPES = r"""// BARS_CHAIN_HITBOX: iron chain and iron bars are thin too.
// The chain is a 3/16 wide column in the middle of its cell.
constexpr float ChainHalfWidth = 1.5f / 16.0f;

inline BlockBox ironChainBox() {
    return {0.5f - ChainHalfWidth, 0.0f, 0.5f - ChainHalfWidth,
            0.5f + ChainHalfWidth, 1.0f, 0.5f + ChainHalfWidth};
}

// Does a bars block join this neighbour? Keep in sync with the barsJoin lambda in
// Chunk::buildMesh (Chunk.hpp): other bars, glass, or a solid block.
inline bool ironBarsJoin(Block other) {
    if (other == Block::IronBars || other == Block::Glass) return true;
    return Chunk::occludesAmbientLight(other)
        && !isThinGroundCover(other) && other != Block::FlowerPot
        && !isOakDoorBlock(other) && !isOakTrapdoorBlock(other);
}

// blockAt(dx, dz) returns the block next to the bars: (0,-1) north, (1,0) east, (0,1) south,
// (-1,0) west. Result is a bit mask: 1 north, 2 east, 4 south, 8 west.
template <class BlockAt>
inline int ironBarsConnections(BlockAt blockAt) {
    return (ironBarsJoin(blockAt(0, -1)) ? 1 : 0)
         | (ironBarsJoin(blockAt(1, 0)) ? 2 : 0)
         | (ironBarsJoin(blockAt(0, 1)) ? 4 : 0)
         | (ironBarsJoin(blockAt(-1, 0)) ? 8 : 0);
}

// The post (2/16 wide) plus one arm per connection. Returns how many boxes were written.
inline int ironBarsBoxes(int connections, BlockBox out[5]) {
    constexpr float lo = 7.0f / 16.0f;
    constexpr float hi = 9.0f / 16.0f;
    int count = 0;
    out[count++] = {lo, 0.0f, lo, hi, 1.0f, hi};
    if (connections & 1) out[count++] = {lo, 0.0f, 0.0f, hi, 1.0f, lo};
    if (connections & 2) out[count++] = {hi, 0.0f, lo, 1.0f, 1.0f, hi};
    if (connections & 4) out[count++] = {lo, 0.0f, hi, hi, 1.0f, 1.0f};
    if (connections & 8) out[count++] = {0.0f, 0.0f, lo, lo, 1.0f, hi};
    return count;
}

"""
rep("DoorShape.hpp",
    "// True (and `box` filled in) for blocks that do not fill their whole cell.\n",
    SHAPES + "// True (and `box` filled in) for blocks that do not fill their whole cell.\n"
    "// (Iron bars are not here: their shape depends on the neighbours, see ironBarsBoxes.)\n",
    "shapes")
rep("DoorShape.hpp",
    "inline bool partialBlockBox(Block block, BlockBox& box) {\n",
    "inline bool partialBlockBox(Block block, BlockBox& box) {\n"
    "    if (block == Block::IronChain) {   // BARS_CHAIN_HITBOX\n"
    "        box = ironChainBox();\n"
    "        return true;\n"
    "    }\n",
    "partialBlockBox")

# ------------------------------------------------------------------ BlockRaycast.cpp
rep("BlockRaycast.cpp",
    "        } else if (block != Block::Air && !isAnyWater(block)) {   // WATER_GEN\n",
    """        } else if (block == Block::IronBars) {   // BARS_CHAIN_HITBOX
            // A post plus one arm towards every neighbour the bars join: the ray goes on
            // when it passes between them.
            const int barConnections = ironBarsConnections([&](int dx, int dz) {
                Block neighbour = Block::Air;
                if (!world.tryGetBlockAtWorld(voxelX + dx, voxelY, voxelZ + dz, neighbour)) {
                    neighbour = Block::Air;
                }
                return neighbour;
            });
            BlockBox barBoxes[5];
            const int barBoxCount = ironBarsBoxes(barConnections, barBoxes);
            float bestDistance = infinity;
            BlockFace bestFace = enteredFace;
            for (int index = 0; index < barBoxCount; ++index) {
                float boxDistance = 0.0f;
                BlockFace boxFace = enteredFace;
                if (hitsBox(origin, direction, voxelX, voxelY, voxelZ, barBoxes[index],
                            maxDistance, boxDistance, boxFace)
                    && boxDistance < bestDistance) {
                    bestDistance = boxDistance;
                    bestFace = boxFace;
                }
            }
            if (bestDistance < infinity) {
                hit = {{voxelX, voxelY, voxelZ},
                       neighbourOutside(voxelX, voxelY, voxelZ, bestFace),
                       bestFace, block, bestDistance};
                return true;
            }
        } else if (block != Block::Air && !isAnyWater(block)) {   // WATER_GEN
""",
    "raycast bars")

if failures:
    print("Nothing was written. These anchors do not match your current files:\n")
    print("\n".join(failures))
    sys.exit(1)

for name, text in files.items():
    path = src / name
    shutil.copy2(path, str(path) + ".before_bars_chain_hitbox")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
print(MARK, "done")
