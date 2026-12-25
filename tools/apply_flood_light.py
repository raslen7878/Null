#!/usr/bin/env python3
"""FLOOD_SKY_LIGHT: horizontal sky-light spreading in Chunk::rebuildMesh.

Requires tools/apply_smooth_light.py to have been applied first.
Usage: python3 tools/apply_flood_light.py   (run from the project root)
Idempotent: does nothing if the marker is already present.
"""
import shutil
import sys
from pathlib import Path

TARGET = Path("src/Chunk.hpp")
BACKUP = Path("src/Chunk.hpp.before_flood_light")
MARKER = "FLOOD_SKY_LIGHT"

START = "        constexpr int LightSpan = Size + 2;\n"
END = "        // Average the sky light of the 4 cells in front of a face corner,\n"

NEW_SECTION = """        // FLOOD_SKY_LIGHT: the grid has a LightBorder-wide margin and light
        // spreads sideways (and into caves) losing LightFalloff per block.
        constexpr int LightBorder = 4;
        constexpr float LightFalloff = 0.12f;
        constexpr int LightSpan = Size + 2 * LightBorder;
        const std::size_t gridCells =
            static_cast<std::size_t>(LightSpan) * LightSpan * Height;
        std::vector<float> skyGrid(gridCells, 1.0f);
        std::vector<unsigned char> openCell(gridCells, 0);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + LightBorder) * LightSpan + (lx + LightBorder)) * Height + cellY);
        };
        for (int lz = -LightBorder; lz < Size + LightBorder; ++lz) {
            for (int lx = -LightBorder; lx < Size + LightBorder; ++lx) {
                const bool inside = lx >= 0 && lx < Size && lz >= 0 && lz < Size;
                float incoming = 1.0f;
                for (int cellY = Height - 1; cellY >= 0; --cellY) {
                    const std::size_t at = skyIndex(lx, cellY, lz);
                    skyGrid[at] = incoming;
                    const Block cellBlock = inside
                        ? get(lx, cellY, lz)
                        : getWorldBlock(x * Size + lx, cellY, z * Size + lz);
                    openCell[at] = occludesAmbientLight(cellBlock) ? 0 : 1;
                    incoming = skyLightAfterBlock(cellBlock, incoming);
                }
            }
        }
        {
            const std::size_t strideX = Height;
            const std::size_t strideZ = static_cast<std::size_t>(LightSpan) * Height;
            for (int pass = 0; pass < LightBorder; ++pass) {
                for (int lz = -LightBorder + 1; lz < Size + LightBorder - 1; ++lz) {
                    for (int lx = -LightBorder + 1; lx < Size + LightBorder - 1; ++lx) {
                        for (int cellY = 0; cellY < Height; ++cellY) {
                            const std::size_t at = skyIndex(lx, cellY, lz);
                            if (!openCell[at] || skyGrid[at] >= 1.0f) continue;
                            float best = skyGrid[at];
                            const std::size_t around[4] = {
                                at - strideX, at + strideX, at - strideZ, at + strideZ};
                            for (const std::size_t n : around) {
                                if (openCell[n] && skyGrid[n] - LightFalloff > best) {
                                    best = skyGrid[n] - LightFalloff;
                                }
                            }
                            if (cellY > 0 && openCell[at - 1]
                                && skyGrid[at - 1] - LightFalloff > best) {
                                best = skyGrid[at - 1] - LightFalloff;
                            }
                            if (cellY + 1 < Height && openCell[at + 1]
                                && skyGrid[at + 1] - LightFalloff > best) {
                                best = skyGrid[at + 1] - LightFalloff;
                            }
                            skyGrid[at] = best;
                        }
                    }
                }
            }
        }
        const auto skyAt = [&](int lx, int cellY, int lz) -> float {
            if (cellY >= Height) return 1.0f;
            if (cellY < 0) return 0.0f;
            constexpr int lowest = -LightBorder;
            constexpr int highest = Size + LightBorder - 1;
            lx = lx < lowest ? lowest : (lx > highest ? highest : lx);
            lz = lz < lowest ? lowest : (lz > highest ? highest : lz);
            return skyGrid[skyIndex(lx, cellY, lz)];
        };
"""


def main() -> int:
    if not TARGET.exists():
        print(f"ERROR: {TARGET} not found (run from the project root)")
        return 1
    text = TARGET.read_text()
    if MARKER in text:
        print("Already applied, nothing to do.")
        return 0
    if "SMOOTH_SKY_LIGHT" not in text:
        print("ERROR: apply tools/apply_smooth_light.py first")
        return 1
    if text.count(START) != 1 or text.count(END) != 1:
        print("ERROR: grid section anchors not found exactly once")
        return 1
    begin = text.index(START)
    finish = text.index(END)
    if finish <= begin:
        print("ERROR: anchors in the wrong order")
        return 1

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"Backup: {BACKUP}")

    TARGET.write_text(text[:begin] + NEW_SECTION + text[finish:])

    check = TARGET.read_text()
    if MARKER not in check or "smoothSky(face, corner, localX, y, localZ)" not in check:
        print("ERROR: verification failed, restoring backup")
        shutil.copy2(BACKUP, TARGET)
        return 1
    print("Flood-fill sky light applied to src/Chunk.hpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
