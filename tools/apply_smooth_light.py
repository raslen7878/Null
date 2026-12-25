#!/usr/bin/env python3
"""SMOOTH_SKY_LIGHT: per-corner sky light averaging in Chunk::rebuildMesh.

Usage: python3 tools/apply_smooth_light.py   (run from the project root)
Idempotent: does nothing if the marker is already present.
"""
import shutil
import sys
from pathlib import Path

TARGET = Path("src/Chunk.hpp")
BACKUP = Path("src/Chunk.hpp.before_smooth_light")
MARKER = "SMOOTH_SKY_LIGHT"

ANCHOR = "        std::array<float, Height> columnSkyLight{};\n"

BLOCK = """        // SMOOTH_SKY_LIGHT: sky light for this chunk plus a 1-block border, so
        // face corners can average across neighbouring columns.
        constexpr int LightSpan = Size + 2;
        std::vector<float> skyGrid(
            static_cast<std::size_t>(LightSpan) * LightSpan * Height, 1.0f);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + 1) * LightSpan + (lx + 1)) * Height + cellY);
        };
        for (int lz = -1; lz <= Size; ++lz) {
            for (int lx = -1; lx <= Size; ++lx) {
                const bool inside = lx >= 0 && lx < Size && lz >= 0 && lz < Size;
                float incoming = 1.0f;
                for (int cellY = Height - 1; cellY >= 0; --cellY) {
                    skyGrid[skyIndex(lx, cellY, lz)] = incoming;
                    const Block cellBlock = inside
                        ? get(lx, cellY, lz)
                        : getWorldBlock(x * Size + lx, cellY, z * Size + lz);
                    incoming = skyLightAfterBlock(cellBlock, incoming);
                }
            }
        }
        const auto skyAt = [&](int lx, int cellY, int lz) -> float {
            if (cellY >= Height) return 1.0f;
            if (cellY < 0) return 0.0f;
            lx = lx < -1 ? -1 : (lx > Size ? Size : lx);
            lz = lz < -1 ? -1 : (lz > Size ? Size : lz);
            return skyGrid[skyIndex(lx, cellY, lz)];
        };
        // Average the sky light of the 4 cells in front of a face corner,
        // ignoring cells that are solid.
        const auto smoothSky = [&](int face, int corner, int lx, int cellY, int lz) {
            constexpr int faceNormals[6][3] = {
                {-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, -1}, {0, 0, 1}
            };
            const int axis = face / 2;
            const int tA = (axis + 1) % 3;
            const int tB = (axis + 2) % 3;
            const int base[3] = {lx + faceNormals[face][0], cellY + faceNormals[face][1],
                                 lz + faceNormals[face][2]};
            const int dA = FaceCornerOffsets[face][corner][tA] > 0.5f ? 1 : -1;
            const int dB = FaceCornerOffsets[face][corner][tB] > 0.5f ? 1 : -1;
            float sum = 0.0f;
            int count = 0;
            for (int a = 0; a <= 1; ++a) {
                for (int b = 0; b <= 1; ++b) {
                    int c[3] = {base[0], base[1], base[2]};
                    c[tA] += a * dA;
                    c[tB] += b * dB;
                    const bool center = (a == 0 && b == 0);
                    if (center || !occludesAmbientLight(getWorldBlock(
                            x * Size + c[0], c[1], z * Size + c[2]))) {
                        sum += skyAt(c[0], c[1], c[2]);
                        ++count;
                    }
                }
            }
            return sum / static_cast<float>(count);
        };
"""

OLD_CORNER = """                            const float faceLight = blockFaceLight(
                                static_cast<BlockFace>(face),
                                columnSkyLight[static_cast<std::size_t>(y)]);
                            float cornerLight[4];
                            for (int corner = 0; corner < 4; ++corner) {
                                cornerLight[corner] = faceLight * cornerOcclusion(
                                    getWorldBlock, worldX, y, worldZ, face, corner);
                            }
"""

NEW_CORNER = """                            float cornerLight[4];
                            for (int corner = 0; corner < 4; ++corner) {
                                cornerLight[corner] = blockFaceLight(
                                    static_cast<BlockFace>(face),
                                    smoothSky(face, corner, localX, y, localZ))
                                    * cornerOcclusion(getWorldBlock, worldX, y,
                                                      worldZ, face, corner);
                            }
"""


def main() -> int:
    if not TARGET.exists():
        print(f"ERROR: {TARGET} not found (run from the project root)")
        return 1
    text = TARGET.read_text()
    if MARKER in text:
        print("Already applied, nothing to do.")
        return 0
    if text.count(ANCHOR) != 1:
        print("ERROR: columnSkyLight anchor not found exactly once")
        return 1
    if text.count(OLD_CORNER) != 1:
        print("ERROR: old corner-light block not found exactly once")
        return 1

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"Backup: {BACKUP}")

    text = text.replace(ANCHOR, ANCHOR + BLOCK, 1)
    text = text.replace(OLD_CORNER, NEW_CORNER, 1)
    TARGET.write_text(text)

    check = TARGET.read_text()
    if "smoothSky(face, corner, localX, y, localZ)" not in check or MARKER not in check:
        print("ERROR: verification failed, restoring backup")
        shutil.copy2(BACKUP, TARGET)
        return 1
    print("Smooth sky light applied to src/Chunk.hpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
