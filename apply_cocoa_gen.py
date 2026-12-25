#!/usr/bin/env python3
"""Cocoa pods on natural jungle trees (a pass after the trees, like the vines).
Run from the project root, after apply_cocoa.py. New chunks only: chunks that were
already generated and saved do not change."""
import pathlib
import re
import shutil
import sys

MARK = "COCOA_V1_GEN"
WORLD = pathlib.Path("src/World.cpp")
CHUNK_HPP = pathlib.Path("src/Chunk.hpp")

FUNCTION = r'''// COCOA_V1: cocoa pods on the trunks of jungle trees. A pass after the trees, like the vines:
// it looks for jungle logs with air at their side, so it works for every jungle tree shape.
constexpr std::uint64_t JungleCocoaSalt = 4711;

void placeJungleCocoa(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    static const int podDirX[4] = {0, 1, 0, -1};
    static const int podDirZ[4] = {-1, 0, 1, 0};
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome))
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 40);
            // from 2 blocks above the ground: the one-block jungle bushes are left alone
            for (int y = column.height + 2; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::JungleLog)
                    continue;
                for (int facing = 0; facing < 4; ++facing) {
                    const int x = localX + podDirX[facing];
                    const int z = localZ + podDirZ[facing];
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize)
                        continue;
                    if (chunk.get(x, y, z) != Block::Air)
                        continue;
                    if (coordinateRandom(seed, worldX * 4 + facing, worldZ + y * 4099,
                                         JungleCocoaSalt) >= 0.03f) {
                        continue;
                    }
                    const int stage = std::min(
                        2, static_cast<int>(coordinateRandom(seed, worldX + y * 31,
                                                             worldZ * 4 + facing,
                                                             JungleCocoaSalt + 1) *
                                            3.0f));
                    chunk.set(x, y, z, cocoaBlock(stage, facing));
                }
            }
        }
    }
}

'''


def main():
    for path in (WORLD, CHUNK_HPP):
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
    if "CocoaState0" not in CHUNK_HPP.read_text(encoding="utf-8"):
        sys.exit("Run apply_cocoa.py first (the cocoa blocks are missing from Chunk.hpp).")
    raw = WORLD.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if MARK in text or "placeJungleCocoa" in text:
        print("Already applied, nothing to do.")
        return

    # 1. the function, right before the swamp decoration that follows the jungle vines
    anchor = r"[ \t]*// SWAMP_DECOR: lily pads replace the top water cell"
    text, n = re.subn(anchor, lambda m: FUNCTION.replace("COCOA_V1:", MARK + ":") + m.group(0), text)
    if n != 1:
        sys.exit(f"Cannot find the swamp decoration comment in {WORLD} ({n} matches). Nothing was changed.")

    # 2. the call, next to the call of placeJungleVines (same arguments)
    call = r"([ \t]*)(?<!void )placeJungleVines\(([^;{}]*)\);[^\n]*\n"
    text, n = re.subn(call, lambda m: m.group(0) + m.group(1) + "placeJungleCocoa(" + m.group(2)
                      + "); // " + MARK + "\n", text)
    if n != 1:
        sys.exit(f"Cannot find the one call of placeJungleVines in {WORLD} ({n} matches). Nothing was changed.\n"
                 "Send me the result of:  grep -n placeJungleVines src/World.cpp")

    shutil.copy2(WORLD, str(WORLD) + ".bak_cocoa_gen")
    WORLD.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("patched", WORLD)
    print("Rebuild: cmake --build build --target mini_voxel (only World.cpp is recompiled)")


if __name__ == "__main__":
    main()
