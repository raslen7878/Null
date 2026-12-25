#!/usr/bin/env python3
"""SWAMP_IMPROVE: a more convincing swamp (only src/World.cpp changes).

 Terrain : wider and deeper ponds, a slightly lower flat base so water reaches further,
           more shallow puddles between the hummocks.
 Plants  : thicker tall grass and ferns on the swamp floor, much more sugar cane on the
           pond edges (also on mud), more mushrooms.
 Trees   : swamp oaks drape vines on every side of the canopy (not only straight down under
           the leaves), a bit more often and up to 4 blocks long.

Chunks already saved in your world keep their old look; only chunks generated after the
rebuild change (use a new world / unexplored area to see everything).
Marker SWAMP_IMPROVE, backup World.cpp.before_swamp_improve. Run from the project root;
--dry-run only checks.
"""
import sys
from pathlib import Path

MARK = "SWAMP_IMPROVE"
EDITS = [
    ("pond cover",
     "constexpr float PondCover = 0.10f;   // lower = more ponds",
     "constexpr float PondCover = -0.04f;   // SWAMP_IMPROVE: lower = more ponds"),
    ("pond depth / base",
     "float swampHeight = static_cast<float>(SeaLevel) + 0.8f\n"
     "                + hills * 1.0f + detail * 0.5f - pond * 3.0f;",
     "float swampHeight = static_cast<float>(SeaLevel) + 0.55f   // SWAMP_IMPROVE\n"
     "                + hills * 0.8f + detail * 0.4f - pond * 3.8f;"),
    ("shallow puddles",
     "swampHeight += hummocks * 1.0f - shallowPond * 1.1f;",
     "swampHeight += hummocks * 0.9f - shallowPond * 1.5f;   // SWAMP_IMPROVE"),
    ("swamp plants",
     "                density.shortGrass = 0.20f;\n                density.ferns = 0.07f;",
     "                density.shortGrass = 0.24f;   // SWAMP_IMPROVE\n"
     "                density.tallGrass = 0.12f;\n                density.ferns = 0.11f;"),
    ("swamp sugar cane",
     "            if (waterSide && (column.top == Block::Grass || column.top == Block::Dirt\n"
     "                              || column.top == Block::Sand)\n"
     "                && coordinateRandom(seed, worldX, worldZ, SugarCaneSalt) < 0.035f) {",
     "            const float caneChance = column.biome == BiomeType::Swamp ? 0.10f : 0.035f;   // SWAMP_IMPROVE\n"
     "            if (waterSide && (column.top == Block::Grass || column.top == Block::Dirt\n"
     "                              || column.top == Block::Sand\n"
     "                              || (column.biome == BiomeType::Swamp\n"
     "                                  && column.top == Block::MudBlock))\n"
     "                && coordinateRandom(seed, worldX, worldZ, SugarCaneSalt) < caneChance) {"),
    ("swamp mushrooms",
     "                    ? 0.045f : 0.030f;",
     "                    ? 0.060f : 0.030f;   // SWAMP_IMPROVE"),
    ("vine chance",
     "if (coordinateRandom(seed, worldX, worldZ + y * 4099, SwampVineSalt) >= 0.20f) {",
     "if (coordinateRandom(seed, worldX, worldZ + y * 4099, SwampVineSalt) >= 0.30f) {   // SWAMP_IMPROVE"),
    ("vine length",
     "coordinateRandom(seed, worldX + y * 17, worldZ, SwampVineLengthSalt) * 3.0f);",
     "coordinateRandom(seed, worldX + y * 17, worldZ, SwampVineLengthSalt) * 4.0f);"),
]

SIDE_OLD = """                for (int step = 0; step < length; ++step) {
                    const int vineY = y - 1 - step;
                    if (vineY <= 0 || chunk.get(localX, vineY, localZ) != Block::Air) break;
                    chunk.set(localX, vineY, localZ, Block::Vine);
                }
            }
        }
    }
}

}

namespace {
"""
SIDE_NEW = """                for (int step = 0; step < length; ++step) {
                    const int vineY = y - 1 - step;
                    if (vineY <= 0 || chunk.get(localX, vineY, localZ) != Block::Air) break;
                    chunk.set(localX, vineY, localZ, Block::Vine);
                }
            }
        }
    }
    // SWAMP_IMPROVE: vines also hang from the side of the canopy (leaf next to an air cell).
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::Swamp) continue;
            const int top = std::min(ChunkHeight - 2, column.height + 24);
            for (int y = column.height + 3; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Leaves) continue;
                static const int Dx[4] = {1, -1, 0, 0};
                static const int Dz[4] = {0, 0, 1, -1};
                for (int side = 0; side < 4; ++side) {
                    const int nx = localX + Dx[side];
                    const int nz = localZ + Dz[side];
                    if (nx < 0 || nz < 0 || nx >= ChunkSize || nz >= ChunkSize) continue;
                    if (chunk.get(nx, y, nz) != Block::Air) continue;
                    const int worldX = chunk.x * ChunkSize + nx;
                    const int worldZ = chunk.z * ChunkSize + nz;
                    if (coordinateRandom(seed, worldX + side * 31, worldZ + y * 6151,
                                         SwampVineSalt) >= 0.14f) continue;
                    const int length = 1 + static_cast<int>(coordinateRandom(
                        seed, worldX, worldZ + y * 17, SwampVineLengthSalt) * 4.0f);
                    for (int step = 0; step < length; ++step) {
                        const int vineY = y - step;
                        if (vineY <= 0 || chunk.get(nx, vineY, nz) != Block::Air) break;
                        chunk.set(nx, vineY, nz, Block::Vine);
                    }
                }
            }
        }
    }
}

}

namespace {
"""


def main():
    root = Path.cwd()
    dry = "--dry-run" in sys.argv
    path = root / "src" / "World.cpp"
    if not path.exists():
        sys.exit(f"{MARK}: src/World.cpp not found - run from the project root. Nothing changed.")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print(f"{MARK}: already applied.")
        return
    for label, old, _ in EDITS + [("vine sides", SIDE_OLD, "")]:
        if text.count(old) != 1:
            sys.exit(f"{MARK}: nothing changed. Anchor '{label}' found {text.count(old)} times "
                     f"(expected 1). Was World.cpp edited? Send it to me.")
    if dry:
        print(f"{MARK}: dry run OK - World.cpp would be patched.")
        return
    for _, old, new in EDITS:
        text = text.replace(old, new, 1)
    text = text.replace(SIDE_OLD, SIDE_NEW, 1)
    backup = path.with_name("World.cpp.before_swamp_improve")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(text, encoding="utf-8")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
