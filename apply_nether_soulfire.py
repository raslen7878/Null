#!/usr/bin/env python3
"""Nether Soul Sand Valley: soul fire (sparse blue flames on the valley floor).

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_fossils.py:

    python3 apply_nether_soulfire.py            # apply
    python3 apply_nether_soulfire.py --restore  # undo, using the .before_nether_soulfire backups

What it changes
  nether/NetherChunk.hpp        new block SoulFire: a cross-shaped plant (no collision, breaks
                                instantly, breaks with the block under it) that emits light
  nether/NetherTextureAtlas.hpp new tile SoulFire (first frame of soul_fire_0.png)
  nether/generate_atlas.py      the new texture
  nether/CMakeLists.txt         atlas depends on the new texture (skipped with a note if the
                                file differs from what this script expects)
  nether/NetherWorld.cpp        growSoulFire(): about 1 soul sand / soul soil surface block in
                                110 in a Soul Sand Valley gets a flame on top; decided per
                                column from world coordinates, so chunk borders do not matter
  tests/NetherWorldTests.cpp    soul fire tests (properties, textures, stands only on soul
                                sand / soul soil, appears in the valleys); the old "plants only
                                grow on nylium" check now skips soul fire
NetherGame.cpp needs no change: it already draws, breaks and removes every isPlant() block.
There is no damage to the player yet (the Nether player files are temporary).
The texture is looked up in nether/assets/textures/block/ (soul_fire_0.png) or copied from
nether/assets/textures/. Every changed file is first copied to <file>.before_nether_soulfire.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_soulfire"
TEXTURE_DIR = ROOT / "nether" / "assets" / "textures" / "block"
TEXTURE_PARENT = ROOT / "nether" / "assets" / "textures"
TEXTURES = ("soul_fire_0.png",)

PATCHES = {
    'nether/NetherChunk.hpp': [
        (r'''    BoneBlockZ   // axis along z
};''',
         r'''    BoneBlockZ,  // axis along z
    SoulFire     // blue flame standing on soul sand / soul soil
};'''),
        (r'''        || block == Block::CrimsonRoots;
}''',
         r'''        || block == Block::CrimsonRoots || block == Block::SoulFire;
}'''),
        (r'''        || block == Block::Shroomlight || block == Block::MagmaBlock;''',
         r'''        || block == Block::Shroomlight || block == Block::MagmaBlock
        || block == Block::SoulFire;'''),
    ],
    'nether/NetherTextureAtlas.hpp': [
        (r'''    BoneBlockTop,
    DestroyStage0,''',
         r'''    BoneBlockTop,
    SoulFire,
    DestroyStage0,'''),
        (r'''    case Block::BoneBlockZ: return TextureTile::BoneBlockSide;
''',
         r'''    case Block::BoneBlockZ: return TextureTile::BoneBlockSide;
    case Block::SoulFire: return TextureTile::SoulFire;
'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/bone_block_top.png", "Bone block top (axis end)"),
''',
         r'''    ("block/bone_block_top.png", "Bone block top (axis end)"),
    ("block/soul_fire_0.png", "Soul fire (first animation frame)"),
'''),
    ],
    'nether/NetherWorld.cpp': [
        (r'''// Ground cover on warped nylium: roots, sprouts, fungi and twisting vines.
''',
         r'''// Soul fire: sparse blue flames on the soul sand and soul soil of the Soul Sand
// Valleys. Every column is decided on its own from world coordinates, so nothing
// depends on the neighbouring chunks.
void growSoulFire(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = chunk.chunkX() * Chunk::Size + localX;
            const int worldZ = chunk.chunkZ() * Chunk::Size + localZ;
            for (int y = World::LavaSeaLevel + 1; y < Chunk::Height - 8; ++y) {
                const Block ground = chunk.get(localX, y, localZ);
                if ((ground != Block::SoulSand && ground != Block::SoulSoil)
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                if (blockHash(seed + 0x50f1ULL, worldX, y, worldZ) % 1000U >= 9U) continue;
                // Soul sand patches also exist in the Nether Wastes: flames only in valleys.
                if (World::biomeAt(worldX, worldZ, seed) != Biome::SoulSandValley) continue;
                chunk.set(localX, y + 1, localZ, Block::SoulFire);
            }
        }
    }
}

// Ground cover on warped nylium: roots, sprouts, fungi and twisting vines.
'''),
        (r'''    growFossils(chunk, seed);
''',
         r'''    growFossils(chunk, seed);
    growSoulFire(chunk, seed);
'''),
    ],
    'tests/NetherWorldTests.cpp': [
        # The old "plants only grow on nylium" check must not apply to soul fire.
        (r'''                        if (nether::isPlant(block)) {
                            const nether::Block below = sample.get(x, y - 1, z);
''',
         r'''                        if (nether::isPlant(block) && block != nether::Block::SoulFire) {
                            const nether::Block below = sample.get(x, y - 1, z);
'''),
        (r'''    return passed ? 0 : 1;
}
''',
         r'''    passed &= expect(nether::isPlant(nether::Block::SoulFire)
                     && !nether::isSolidBlock(nether::Block::SoulFire)
                     && nether::isTargetable(nether::Block::SoulFire)
                     && nether::emitsLight(nether::Block::SoulFire)
                     && nether::breakDurationFor(nether::Block::SoulFire) == 0.0f
                     && nether::textureForBlock(nether::Block::SoulFire)
                         == nether::TextureTile::SoulFire
                     && nether::textureForBlockFace(nether::Block::SoulFire, 2)
                         == nether::TextureTile::SoulFire,
                     "soul fire is a light-emitting plant with its own texture");
    {
        // Soul fire only stands on soul sand or soul soil, and the valleys have some.
        int flames = 0;
        bool onSoul = true;
        for (int chunkZ = -8; chunkZ <= 8; ++chunkZ) {
            for (int chunkX = -8; chunkX <= 8; ++chunkX) {
                nether::Chunk chunk(chunkX, chunkZ);
                nether::World::generateChunkData(chunk, world.seed());
                for (int y = 1; y < nether::Chunk::Height; ++y) {
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            if (chunk.get(x, y, z) != nether::Block::SoulFire) continue;
                            ++flames;
                            const nether::Block below = chunk.get(x, y - 1, z);
                            onSoul = onSoul && (below == nether::Block::SoulSand
                                                || below == nether::Block::SoulSoil);
                        }
                    }
                }
            }
        }
        passed &= expect(flames > 0, "Soul Sand Valleys have soul fire");
        passed &= expect(onSoul, "soul fire stands only on soul sand or soul soil");
    }
    return passed ? 0 : 1;
}
'''),
    ],
}

CMAKE_PATCH = (
    'nether/CMakeLists.txt',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_top.png"
''',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/bone_block_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_fire_0.png"
''',
)
CMAKE_MANUAL_LINE = (
    '        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_fire_0.png"\n'
)


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def restore():
    restored = 0
    for relative in sorted(set(PATCHES) | {CMAKE_PATCH[0]}):
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    chunk_header = ROOT / "nether" / "NetherChunk.hpp"
    if not chunk_header.is_file():
        fail("missing nether/NetherChunk.hpp")
    chunk_text = chunk_header.read_text()
    if "BoneBlockZ" not in chunk_text:
        fail("apply_nether_fossils.py must be applied first")
    if "SoulFire" in chunk_text:
        fail("this looks applied already (SoulFire exists). Use --restore first to redo it.")
    names = sorted(set(PATCHES) | {CMAKE_PATCH[0]})
    existing = [r for r in names if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    cmake_note = None
    cmake_relative, cmake_old, cmake_new = CMAKE_PATCH
    cmake_path = ROOT / cmake_relative
    if cmake_path.is_file():
        cmake_text = cmake_path.read_text()
        if cmake_text.count(cmake_old) == 1:
            results[cmake_relative] = cmake_text.replace(cmake_old, cmake_new)
        else:
            cmake_note = ("nether/CMakeLists.txt was not changed (its texture list differs from "
                          "what this script expects). Add this line to the atlas texture "
                          "list so it rebuilds when the texture changes:\n" + CMAKE_MANUAL_LINE)
    else:
        cmake_note = "nether/CMakeLists.txt not found; the atlas dependency list was not changed."

    missing = []
    for name in TEXTURES:
        if (TEXTURE_DIR / name).is_file():
            continue
        if (TEXTURE_PARENT / name).is_file():
            shutil.copyfile(TEXTURE_PARENT / name, TEXTURE_DIR / name)
            print(f"copied {name} into nether/assets/textures/block/")
        else:
            missing.append(name)
    if missing:
        fail("missing textures: " + ", ".join(missing)
             + " (put them in nether/assets/textures/block/)")

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    if cmake_note:
        print("\nNOTE: " + cmake_note)

    print("\nDone. Rebuild (the atlas regenerates) and test; look for blue flames in a Soul Sand Valley.")
    print("To undo: python3 apply_nether_soulfire.py --restore")


if __name__ == "__main__":
    main()
