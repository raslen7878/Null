#!/usr/bin/env python3
"""SNOW_LOOK: snowy biomes closer to Minecraft (src/World.cpp).

Differences from vanilla that this fixes:
  1. The ground of Snowy Tundra / Snowy Taiga was a patchwork of full white snow BLOCKS and
     snowy-grass columns (and only the grass columns got a snow layer), so the surface was a
     mosaic of two textures at two heights. Vanilla snowy ground is uniform: every column is
     a snow-covered grass block with a snow layer on it. Now the patches are gone.
  2. Spruce trees in the snowy taiga had bare dark leaves. In vanilla the crown is covered
     with snow. Now a snow layer is placed on top of the highest spruce leaf of every column.

New chunks only: already generated/saved chunks keep their old look (a visible seam appears
at the border of explored areas). Use a new world, or delete the chunk files, to see all of it.

Idempotent. Backup: src/World.cpp.before_snow_look. Run from the project root, then rebuild.
"""
import sys
from pathlib import Path

MARK = "SNOW_LOOK"


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "World.cpp").exists():
            return c / "src" / "World.cpp"
    sys.exit("src/World.cpp not found - run from the project root.")


def sub(t, old, new, what):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. {what}: expected 1 match, found {t.count(old)}")
    return t.replace(old, new)


TUNDRA_OLD = """        column.top = perlin2(fieldSeed(seed, 67), x / 10.0f, z / 10.0f) > 0.40f
            ? Block::Snow : Block::SnowyGrass;
"""
TUNDRA_NEW = """        column.top = Block::SnowyGrass;   // SNOW_LOOK: uniform snow cover, no full snow blocks
"""
TAIGA_OLD = """        column.top = perlin2(fieldSeed(seed, 73), x / 10.0f, z / 10.0f) > 0.45f
            ? Block::Snow : Block::SnowyGrass;
"""
TAIGA_NEW = """        column.top = Block::SnowyGrass;   // SNOW_LOOK
"""

LAYER_OLD = """            chunk.set(localX, y, localZ, Block::SnowLayer);
        }
    }
}
"""
LAYER_NEW = """            chunk.set(localX, y, localZ, Block::SnowLayer);
        }
    }
    // SNOW_LOOK: the crowns of snowy-taiga spruces are covered with snow, like in vanilla.
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::SnowyTaiga) continue;
            const int lowest = column.height + 1;
            const int highest = std::min(ChunkHeight - 2, column.height + 16);
            for (int y = highest; y >= lowest; --y) {
                const Block block = chunk.get(localX, y, localZ);
                if (block == Block::Air) continue;
                if (block == Block::SpruceLeaves
                    && chunk.get(localX, y + 1, localZ) == Block::Air) {
                    chunk.set(localX, y + 1, localZ, Block::SnowLayer);
                }
                break;   // only the highest solid block of the column
            }
        }
    }
}
"""


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    n = sub(t, TUNDRA_OLD, TUNDRA_NEW, "tundra ground")
    n = sub(n, TAIGA_OLD, TAIGA_NEW, "snowy taiga ground")
    n = sub(n, LAYER_OLD, LAYER_NEW, "placeSnowLayers")
    b = p.with_name("World.cpp.before_snow_look")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/World.cpp. Now: cmake --build build (and explore NEW chunks)")


main()
