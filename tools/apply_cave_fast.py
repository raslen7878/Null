#!/usr/bin/env python3
"""CAVE_FAST: faster cave carving with the SAME result (no generator version change).

The cave noise is sampled on a 4-block lattice and interpolated, so every value inside a
lattice cell lies between the smallest and largest of its 8 corner values. A cell where
no carver can possibly fire is skipped without evaluating a single block. The carvers
themselves are untouched, so the carved caves are identical to before.
Also skips the lattice layers above the highest surface of the chunk (never sampled).

Usage: python3 tools/apply_cave_fast.py   (project root)
Idempotent; makes src/World.cpp.before_cave_fast first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_cave_fast")
MARK = "CAVE_FAST"

START = "void carveCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n"
END = "\n}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory"

NEW_FUNCTION = """void carveCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    // CAVE_FAST: the lattice only needs the layers up to the highest surface in the chunk.
    int highestSurface = 0;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            highestSurface = std::max(highestSurface, grid.at(localX, localZ).height);
        }
    }
    const int layersNeeded = std::min(CaveLattice::Layers, (highestSurface - 4) / CaveLattice::Step + 2);

    CaveLattice lattice;
    for (int j = 0; j < layersNeeded; ++j) {
        for (int k = 0; k < CaveLattice::Columns; ++k) {
            for (int i = 0; i < CaveLattice::Columns; ++i) {
                const float wx = static_cast<float>(chunk.x * ChunkSize + i * CaveLattice::Step);
                const float wy = static_cast<float>(j * CaveLattice::Step);
                const float wz = static_cast<float>(chunk.z * ChunkSize + k * CaveLattice::Step);
                const std::size_t at = static_cast<std::size_t>(CaveLattice::index(i, k, j));
                // Two independent fields; a tunnel is where both are close to zero.
                lattice.tubeA[at] = perlin3(fieldSeed(seed, 21), wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeB[at] = perlin3(fieldSeed(seed, 22), wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.cavern[at] =
                    perlin3(fieldSeed(seed, 23), wx / 34.0f, wy / 18.0f, wz / 34.0f) * 0.75f
                    + perlin3(fieldSeed(seed, 24), wx / 15.0f, wy / 9.0f, wz / 15.0f) * 0.25f;
                // Small vertical scale: the field changes fast with height, so the
                // regions where it is high are thin horizontal slabs.
                lattice.hall[at] =
                    perlin3(fieldSeed(seed, 25), wx / 46.0f, wy / 6.0f, wz / 46.0f) * 0.8f
                    + perlin3(fieldSeed(seed, 26), wx / 20.0f, wy / 5.0f, wz / 20.0f) * 0.2f;
            }
        }
    }

    // Which carvers can possibly fire inside each 4x4x4 lattice cell. The limits are the
    // extreme values the carvers accept (tunnel radius <= 0.15, cavern > 0.41, hall > 0.40),
    // widened a little to stay safe against rounding of the interpolation.
    struct CellFlags { bool tunnel; bool cavern; bool hall; };
    constexpr float Slack = 1.0e-4f;
    constexpr int CellsPerSide = ChunkSize / CaveLattice::Step;
    std::array<CellFlags, CellsPerSide * CellsPerSide * CaveLattice::Layers> cells{};
    for (int j = 0; j < layersNeeded - 1; ++j) {
        for (int k = 0; k < CellsPerSide; ++k) {
            for (int i = 0; i < CellsPerSide; ++i) {
                float lowA = 1.0e9f, highA = -1.0e9f, lowB = 1.0e9f, highB = -1.0e9f;
                float highCavern = -1.0e9f, highHall = -1.0e9f;
                for (int dj = 0; dj <= 1; ++dj) {
                    for (int dk = 0; dk <= 1; ++dk) {
                        for (int di = 0; di <= 1; ++di) {
                            const std::size_t at = static_cast<std::size_t>(
                                CaveLattice::index(i + di, k + dk, j + dj));
                            lowA = std::min(lowA, lattice.tubeA[at]);
                            highA = std::max(highA, lattice.tubeA[at]);
                            lowB = std::min(lowB, lattice.tubeB[at]);
                            highB = std::max(highB, lattice.tubeB[at]);
                            highCavern = std::max(highCavern, lattice.cavern[at]);
                            highHall = std::max(highHall, lattice.hall[at]);
                        }
                    }
                }
                CellFlags& flags = cells[static_cast<std::size_t>((j * CellsPerSide + k) * CellsPerSide + i)];
                flags.tunnel = !(lowA >= 0.15f + Slack || highA <= -0.15f - Slack
                                 || lowB >= 0.15f + Slack || highB <= -0.15f - Slack);
                flags.cavern = highCavern > 0.41f - Slack;
                flags.hall = highHall > 0.40f - Slack;
            }
        }
    }

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int surface = grid.at(localX, localZ).height;
            const CaveColumn column{surface, ravineStrength(seed, worldX, worldZ)};
            const CaveContext context{lattice, localX, localZ, column};
            const int cellX = localX / CaveLattice::Step;
            const int cellZ = localZ / CaveLattice::Step;
            // Keep a few blocks of rock under the grass and a solid floor at the bottom.
            for (int y = CaveFloor; y <= surface - 4; ++y) {
                const CellFlags& flags = cells[static_cast<std::size_t>(
                    ((y / CaveLattice::Step) * CellsPerSide + cellZ) * CellsPerSide + cellX)];
                // Same four carvers as before; a carver that cannot fire here is skipped.
                if ((flags.tunnel && carveTunnel(context, y))
                    || (flags.cavern && carveCavern(context, y))
                    || (flags.hall && carveHall(context, y))
                    || (column.ravine > 0.0f && carveRavine(context, y))) {
                    chunk.set(localX, y, localZ, Block::Air);
                }
            }
        }
    }
}
"""


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    if text.count(START) != 1 or text.count(END) != 1:
        print("ERROR: carveCaves anchors not found exactly once")
        return 1
    begin = text.index(START)
    finish = text.index(END) + len("\n}\n")
    if finish <= begin:
        print("ERROR: anchors in the wrong order")
        return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    CPP.write_text(text[:begin] + NEW_FUNCTION + text[finish:])
    if MARK not in CPP.read_text() or "World::World(std::filesystem::path" not in CPP.read_text():
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Faster caves applied (same caves as before).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
