#!/usr/bin/env python3
"""Nether biomes, part 4: Crimson Forest.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_caves.py, apply_nether_biomes.py, apply_nether_deltas.py,
apply_nether_warped.py and apply_nether_fog.py (apply_nether_sound.py may come
before or after this script):

    python3 apply_nether_crimson.py            # apply
    python3 apply_nether_crimson.py --restore  # undo, using the .before_nether_crimson backups

What it adds
  Blocks: CrimsonNylium, CrimsonStem, NetherWartBlock, CrimsonFungus, CrimsonRoots.
  The biome: rolling ground like the warped forest, crimson nylium floor, huge crimson
  fungi (stem + nether wart cap + shroomlights, same shape code as the warped ones and
  identical across chunk borders), crimson roots and fungi on the ground, a deep
  red-purple fog and slowly sinking red spores. No glowstone inside it.
  Biome sizes: Soul Sand Valleys were taking too much of the map and are now a bit
  rarer, and Crimson Forests are common enough to find (about 10-20% of the map).
  Biome weights are now computed together in one pass, which is faster.
  Sounds: crimson nylium, stems, roots and fungi reuse the warped sounds, nether wart
  blocks the stone sounds (only if apply_nether_sound.py was already applied).
Textures
  Needs crimson_nylium, crimson_nylium_side, crimson_stem, crimson_stem_top,
  crimson_fungus and crimson_roots in nether/assets/textures/block/.
  nether_wart_block.png is not in your texture list: if it is missing, this script
  makes one by turning the hue of warped_wart_block.png from teal to red. Put a real
  nether_wart_block.png there (before or after) and it is used instead; the weeping
  vines of the real crimson forest are not included.
Changed files are first copied to <file>.before_nether_crimson.
"""

import colorsys
import importlib.util
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_crimson"
TEXTURE_DIR = ROOT / "nether" / "assets" / "textures" / "block"
TEXTURE_PARENT = ROOT / "nether" / "assets" / "textures"
TEXTURES = (
    "crimson_nylium.png", "crimson_nylium_side.png", "crimson_stem.png",
    "crimson_stem_top.png", "crimson_fungus.png", "crimson_roots.png",
)

PATCHES = {
    'nether/NetherChunk.hpp': [
        (r'''    TwistingVinesPlant   // the body below the tip
};''',
         r'''    TwistingVinesPlant,  // the body below the tip
    CrimsonNylium,
    CrimsonStem,
    NetherWartBlock,
    CrimsonFungus,
    CrimsonRoots
};'''),
        (r'''        || block == Block::TwistingVinesPlant;
}''',
         r'''        || block == Block::TwistingVinesPlant || block == Block::CrimsonFungus
        || block == Block::CrimsonRoots;
}'''),
    ],
    'nether/NetherTextureAtlas.hpp': [
        (r'''    TwistingVinesPlant,
    DestroyStage0,''',
         r'''    TwistingVinesPlant,
    CrimsonNyliumTop,
    CrimsonNyliumSide,
    CrimsonStem,
    CrimsonStemTop,
    NetherWartBlock,
    CrimsonFungus,
    CrimsonRoots,
    DestroyStage0,'''),
        (r'''    case Block::TwistingVinesPlant: return TextureTile::TwistingVinesPlant;
''',
         r'''    case Block::TwistingVinesPlant: return TextureTile::TwistingVinesPlant;
    case Block::CrimsonNylium: return TextureTile::CrimsonNyliumSide;
    case Block::CrimsonStem: return TextureTile::CrimsonStem;
    case Block::NetherWartBlock: return TextureTile::NetherWartBlock;
    case Block::CrimsonFungus: return TextureTile::CrimsonFungus;
    case Block::CrimsonRoots: return TextureTile::CrimsonRoots;
'''),
        (r'''    if (block == Block::WarpedStem && topOrBottom) return TextureTile::WarpedStemTop;
''',
         r'''    if (block == Block::WarpedStem && topOrBottom) return TextureTile::WarpedStemTop;
    if (block == Block::CrimsonStem && topOrBottom) return TextureTile::CrimsonStemTop;
    if (block == Block::CrimsonNylium) {
        if (face == 2) return TextureTile::CrimsonNyliumTop;
        if (face == 3) return TextureTile::Netherrack;
    }
'''),
    ],
    'nether/NetherWorld.hpp': [
        (r'''    WarpedForest
};''',
         r'''    WarpedForest,
    CrimsonForest
};'''),
        (r'''    float warped;
};''',
         r'''    float warped;
    float crimson;
};'''),
    ],
    'nether/NetherWorld.cpp': [
        (r'''float warpedForestWeight(std::uint64_t seed, int worldX, int worldZ) {''',
         r'''[[maybe_unused]] float warpedForestWeight(std::uint64_t seed, int worldX, int worldZ) {'''),
        (r'''    return smooth(clamp01((value - 0.0f) / 0.22f));''',
         r'''    return smooth(clamp01((value - 0.08f) / 0.22f));'''),
        (r'''// Terrain density at a coarse grid corner.''',
         r'''struct BiomeWeights {
    float valley;
    float deltas;
    float warped;
    float crimson;
};

// All biome weights of a column in one pass. The single-biome functions above
// recompute each other, which is slow inside the terrain loop. The raw noise
// formulas below must match them; biome priority is valley, deltas, warped, crimson.
BiomeWeights biomeWeights(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltasRaw = smooth(clamp01(
        (noise2(seed, x / 95.0f, z / 95.0f, 53U) * 0.75f
         + noise2(seed, x / 40.0f, z / 40.0f, 54U) * 0.25f - 0.02f) / 0.22f));
    const float deltas = deltasRaw * (1.0f - valley);
    const float warpedRaw = smooth(clamp01(
        (noise2(seed, x / 85.0f, z / 85.0f, 55U) * 0.75f
         + noise2(seed, x / 36.0f, z / 36.0f, 56U) * 0.25f - 0.02f) / 0.22f));
    const float warped = warpedRaw * (1.0f - valley) * (1.0f - deltas);
    const float crimsonRaw = smooth(clamp01(
        (noise2(seed, x / 80.0f, z / 80.0f, 57U) * 0.75f
         + noise2(seed, x / 34.0f, z / 34.0f, 58U) * 0.25f + 0.08f) / 0.22f));
    const float crimson = crimsonRaw * (1.0f - valley) * (1.0f - deltas)
        * (1.0f - warped);
    return {valley, deltas, warped, crimson};
}

// Terrain density at a coarse grid corner.'''),
        (r'''    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltas = basaltDeltasWeight(seed, worldX, worldZ);
    const float warped = warpedForestWeight(seed, worldX, worldZ);
    const float floorBroad''',
         r'''    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    const float valley = weights.valley;
    const float deltas = weights.deltas;
    const float warped = weights.warped;
    const float crimson = weights.crimson;
    const float floorBroad'''),
        (r'''    floorShift = lerp(floorShift, 6.0f + floorDetail * 0.7f, warped);
''',
         r'''    floorShift = lerp(floorShift, 6.0f + floorDetail * 0.7f, warped);
    // Crimson Forests: a bit hillier than the warped ones.
    floorShift = lerp(floorShift, 5.0f + floorDetail * 0.95f, crimson);
'''),
        (r'''        * lerp(1.0f, 0.6f, valley) * lerp(1.0f, 0.75f, warped);''',
         r'''        * lerp(1.0f, 0.6f, valley) * lerp(1.0f, 0.75f, warped)
        * lerp(1.0f, 0.8f, crimson);'''),
        (r'''    if (soulValleyWeight(seed, worldX, worldZ) > 0.5f) return Biome::SoulSandValley;
    if (basaltDeltasWeight(seed, worldX, worldZ) > 0.5f) return Biome::BasaltDeltas;
    if (warpedForestWeight(seed, worldX, worldZ) > 0.5f) return Biome::WarpedForest;
    return Biome::NetherWastes;''',
         r'''    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    if (weights.valley > 0.5f) return Biome::SoulSandValley;
    if (weights.deltas > 0.5f) return Biome::BasaltDeltas;
    if (weights.warped > 0.5f) return Biome::WarpedForest;
    if (weights.crimson > 0.5f) return Biome::CrimsonForest;
    return Biome::NetherWastes;'''),
        (r'''            const bool warpedForest = biome == Biome::WarpedForest;
''',
         r'''            const bool warpedForest = biome == Biome::WarpedForest;
            const bool crimsonForest = biome == Biome::CrimsonForest;
'''),
        (r'''                } else if (warpedForest) {
                    top = Block::WarpedNylium;
                    depth = 1;
''',
         r'''                } else if (warpedForest) {
                    top = Block::WarpedNylium;
                    depth = 1;
                } else if (crimsonForest) {
                    top = Block::CrimsonNylium;
                    depth = 1;
'''),
        (r'''!valley && !deltas && !warpedForest && y > LavaSeaLevel + 6; --y) {''',
         r'''!valley && !deltas && !warpedForest && !crimsonForest
                     && y > LavaSeaLevel + 6; --y) {'''),
        (r'''void growWarpedFungi(Chunk& chunk, std::uint64_t seed) {''',
         r'''void growHugeFungi(Chunk& chunk, std::uint64_t seed, Biome biome, Block stem, Block cap,
                   std::uint64_t salt) {'''),
        (r'''blockHash(seed + 0x7ee5ULL, cellX, 7, cellZ);''',
         r'''blockHash(seed + 0x7ee5ULL + salt, cellX, 7, cellZ);'''),
        (r'''            if (World::biomeAt(baseX, baseZ, seed) != Biome::WarpedForest) continue;''',
         r'''            if (World::biomeAt(baseX, baseZ, seed) != biome) continue;'''),
        (r'''                placeIfAir(chunk, baseX, y, baseZ, Block::WarpedStem);''',
         r'''                placeIfAir(chunk, baseX, y, baseZ, stem);'''),
        (r'''light ? Block::Shroomlight : Block::WarpedWartBlock);''',
         r'''light ? Block::Shroomlight : cap);'''),
        (r'''}

Atmosphere World::atmosphereAt(''',
         r'''// Ground cover on crimson nylium: roots and fungi.
void growCrimsonGroundCover(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = chunk.chunkX() * Chunk::Size + localX;
            const int worldZ = chunk.chunkZ() * Chunk::Size + localZ;
            for (int y = World::LavaSeaLevel + 1; y < Chunk::Height - 8; ++y) {
                if (chunk.get(localX, y, localZ) != Block::CrimsonNylium
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                const std::uint32_t roll =
                    blockHash(seed + 0xc41ULL, worldX, y, worldZ) % 100U;
                if (roll < 14U) {
                    chunk.set(localX, y + 1, localZ, Block::CrimsonRoots);
                } else if (roll < 18U) {
                    chunk.set(localX, y + 1, localZ, Block::CrimsonFungus);
                }
            }
        }
    }
}

}

Atmosphere World::atmosphereAt('''),
        (r'''    growWarpedFungi(chunk, seed);
    growWarpedGroundCover(chunk, seed);''',
         r'''    growHugeFungi(chunk, seed, Biome::WarpedForest, Block::WarpedStem,
                  Block::WarpedWartBlock, 0U);
    growHugeFungi(chunk, seed, Biome::CrimsonForest, Block::CrimsonStem,
                  Block::NetherWartBlock, 0x3c1ULL);
    growWarpedGroundCover(chunk, seed);
    growCrimsonGroundCover(chunk, seed);'''),
        (r'''    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltas = basaltDeltasWeight(seed, worldX, worldZ);
    const float warped = warpedForestWeight(seed, worldX, worldZ);
    float r = 0.20f;''',
         r'''    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    const float valley = weights.valley;
    const float deltas = weights.deltas;
    const float warped = weights.warped;
    const float crimson = weights.crimson;
    float r = 0.20f;'''),
        (r'''    return {{r, g, b}, valley, deltas, warped};''',
         r'''    blend(crimson, 0.31f, 0.035f, 0.075f);  // Crimson Forest: deep red-purple
    return {{r, g, b}, valley, deltas, warped, crimson};'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/twisting_vines_plant.png", "Twisting vines plant"),
''',
         r'''    ("block/twisting_vines_plant.png", "Twisting vines plant"),
    ("block/crimson_nylium.png", "Crimson nylium top"),
    ("block/crimson_nylium_side.png", "Crimson nylium side"),
    ("block/crimson_stem.png", "Crimson stem side"),
    ("block/crimson_stem_top.png", "Crimson stem top and bottom"),
    ("block/nether_wart_block.png", "Nether wart block"),
    ("block/crimson_fungus.png", "Crimson fungus"),
    ("block/crimson_roots.png", "Crimson roots"),
'''),
    ],
    'tests/NetherWorldTests.cpp': [
        (r'''                            if (below != nether::Block::WarpedNylium
                                && below != nether::Block::TwistingVinesPlant) {''',
         r'''                            if (below != nether::Block::WarpedNylium
                                && below != nether::Block::CrimsonNylium
                                && below != nether::Block::TwistingVinesPlant) {'''),
        (r'''    return passed ? 0 : 1;
''',
         r'''    {
        // Crimson Forest: find a spot deep inside one, generate the area around it.
        int crimsonX = 0;
        int crimsonZ = 0;
        bool foundCrimsonSpot = false;
        for (int worldZ = -400; worldZ <= 400 && !foundCrimsonSpot; worldZ += 8) {
            for (int worldX = -400; worldX <= 400 && !foundCrimsonSpot; worldX += 8) {
                bool deep = true;
                for (int offset = -16; offset <= 16 && deep; offset += 8) {
                    deep = nether::World::biomeAt(worldX + offset, worldZ, world.seed())
                            == nether::Biome::CrimsonForest
                        && nether::World::biomeAt(worldX, worldZ + offset, world.seed())
                            == nether::Biome::CrimsonForest;
                }
                if (deep) {
                    crimsonX = worldX;
                    crimsonZ = worldZ;
                    foundCrimsonSpot = true;
                }
            }
        }
        passed &= expect(foundCrimsonSpot, "the world has a Crimson Forest");
        if (foundCrimsonSpot) {
            const int centerChunkX = crimsonX >= 0 ? crimsonX / 16 : (crimsonX - 15) / 16;
            const int centerChunkZ = crimsonZ >= 0 ? crimsonZ / 16 : (crimsonZ - 15) / 16;
            bool crimsonStem = false;
            bool crimsonCap = false;
            bool crimsonRoots = false;
            bool crimsonFungus = false;
            bool wrongGround = false;
            bool warpedStuffInCrimson = false;
            long surfaces = 0;
            long nylium = 0;
            for (int chunkZ = centerChunkZ - 2; chunkZ <= centerChunkZ + 2; ++chunkZ) {
                for (int chunkX = centerChunkX - 2; chunkX <= centerChunkX + 2; ++chunkX) {
                    nether::Chunk sample(chunkX, chunkZ);
                    nether::World::generateChunkData(sample, world.seed());
                    for (int z = 0; z < nether::Chunk::Size; ++z) {
                        for (int x = 0; x < nether::Chunk::Size; ++x) {
                            const bool crimsonColumn = nether::World::biomeAt(
                                chunkX * nether::Chunk::Size + x,
                                chunkZ * nether::Chunk::Size + z, world.seed())
                                == nether::Biome::CrimsonForest;
                            for (int y = 1; y < nether::Chunk::Height - 1; ++y) {
                                const nether::Block block = sample.get(x, y, z);
                                crimsonStem = crimsonStem
                                    || block == nether::Block::CrimsonStem;
                                crimsonCap = crimsonCap
                                    || block == nether::Block::NetherWartBlock;
                                crimsonRoots = crimsonRoots
                                    || block == nether::Block::CrimsonRoots;
                                crimsonFungus = crimsonFungus
                                    || block == nether::Block::CrimsonFungus;
                                if ((block == nether::Block::CrimsonRoots
                                     || block == nether::Block::CrimsonFungus)
                                    && sample.get(x, y - 1, z)
                                        != nether::Block::CrimsonNylium) {
                                    wrongGround = true;
                                }
                                if (crimsonColumn
                                    && y > nether::World::LavaSeaLevel
                                    && (block == nether::Block::WarpedNylium
                                        || block == nether::Block::Glowstone)) {
                                    warpedStuffInCrimson = true;
                                }
                                if (crimsonColumn && y > nether::World::LavaSeaLevel
                                    && (block == nether::Block::CrimsonNylium
                                        || block == nether::Block::Netherrack)
                                    && (sample.get(x, y + 1, z) == nether::Block::Air
                                        || nether::isPlant(sample.get(x, y + 1, z)))) {
                                    ++surfaces;
                                    if (block == nether::Block::CrimsonNylium) ++nylium;
                                }
                            }
                        }
                    }
                }
            }
            passed &= expect(crimsonStem && crimsonCap,
                             "Crimson Forests grow huge crimson fungi with nether wart caps");
            passed &= expect(crimsonRoots && crimsonFungus,
                             "Crimson Forest floors have roots and fungi");
            passed &= expect(!wrongGround, "crimson plants only grow on crimson nylium");
            passed &= expect(!warpedStuffInCrimson,
                             "no warped nylium or glowstone inside a Crimson Forest");
            passed &= expect(surfaces > 0 && nylium * 100 / surfaces >= 90,
                             "Crimson Forest ground is crimson nylium");
            const nether::Atmosphere crimsonAir =
                nether::World::atmosphereAt(crimsonX, crimsonZ, world.seed());
            passed &= expect(crimsonAir.crimson > 0.5f
                             && crimsonAir.fog.r > crimsonAir.fog.b + 0.1f
                             && crimsonAir.fog.r > crimsonAir.fog.g + 0.1f,
                             "the Crimson Forest fog is deep red");
        }
        passed &= expect(nether::isPlant(nether::Block::CrimsonRoots)
                         && nether::isPlant(nether::Block::CrimsonFungus)
                         && nether::isSolidBlock(nether::Block::CrimsonStem)
                         && nether::isSolidBlock(nether::Block::NetherWartBlock)
                         && nether::textureForBlockFace(nether::Block::CrimsonNylium, 2)
                             == nether::TextureTile::CrimsonNyliumTop
                         && nether::textureForBlockFace(nether::Block::CrimsonNylium, 3)
                             == nether::TextureTile::Netherrack
                         && nether::textureForBlockFace(nether::Block::CrimsonStem, 3)
                             == nether::TextureTile::CrimsonStemTop
                         && nether::textureForBlock(nether::Block::NetherWartBlock)
                             == nether::TextureTile::NetherWartBlock,
                         "crimson blocks map to their textures and properties");
    }
    return passed ? 0 : 1;
'''),
    ],
}

SOFT_PATCHES = {
    'nether/CMakeLists.txt': [
        (r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines_plant.png"
''',
         r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines_plant.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_nylium.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_nylium_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_stem.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_stem_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_wart_block.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_fungus.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/crimson_roots.png"
'''),
    ],
    'nether/NetherGame.cpp': [
        (r'''        } else {
            continue;
        }
        const float sway''',
         r'''        } else if (pick < atmosphere.warped + atmosphere.deltas
                              + 0.6f * atmosphere.valley + atmosphere.crimson) {
            // crimson spores sink slowly
            velocityX = 0.12f; velocityY = -0.14f; velocityZ = 0.08f;
            color = {1.0f, 0.34f, 0.30f};
        } else {
            continue;
        }
        const float sway'''),
    ],
}

SOFT_NOTES = {
    'nether/NetherGame.cpp': "the crimson spores were skipped",
    'nether/CMakeLists.txt': "the texture dependency list was not extended (harmless: the atlas still rebuilds when generate_atlas.py changes; delete nether_atlas.png in the build folder to force it)",
}

OPTIONAL_PATCHES = {
    'nether/NetherSound.cpp': [
        (r'''    case Block::WarpedWartBlock:
    case Block::Shroomlight:''',
         r'''    case Block::WarpedWartBlock:
    case Block::NetherWartBlock:
    case Block::Shroomlight:'''),
        (r'''    case Block::WarpedNylium:
        material = SoundMaterial::WarpedNylium;''',
         r'''    case Block::WarpedNylium:
    case Block::CrimsonNylium:
        material = SoundMaterial::WarpedNylium;'''),
        (r'''    case Block::WarpedStem:
        material = SoundMaterial::WarpedStem;''',
         r'''    case Block::WarpedStem:
    case Block::CrimsonStem:
        material = SoundMaterial::WarpedStem;'''),
        (r'''    case Block::WarpedRoots:
    case Block::NetherSprouts:''',
         r'''    case Block::WarpedRoots:
    case Block::CrimsonRoots:
    case Block::NetherSprouts:'''),
        (r'''    case Block::WarpedFungus:
        material = SoundMaterial::WarpedFungus;''',
         r'''    case Block::WarpedFungus:
    case Block::CrimsonFungus:
        material = SoundMaterial::WarpedFungus;'''),
    ],
}


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def all_targets():
    targets = set(PATCHES) | set(SOFT_PATCHES)
    if (ROOT / "nether" / "NetherSound.cpp").is_file():
        targets |= set(OPTIONAL_PATCHES)
    return sorted(targets)


def restore():
    restored = 0
    for relative in sorted(set(PATCHES) | set(SOFT_PATCHES) | set(OPTIONAL_PATCHES)):
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    print(f"Done: {restored} file(s) restored. (A generated nether_wart_block.png is left in place.)")


def make_wart_block():
    """Turn warped_wart_block.png (teal) into a red nether_wart_block.png."""
    target = TEXTURE_DIR / "nether_wart_block.png"
    if target.is_file():
        return
    if (TEXTURE_PARENT / "nether_wart_block.png").is_file():
        shutil.copyfile(TEXTURE_PARENT / "nether_wart_block.png", target)
        print("copied nether_wart_block.png into nether/assets/textures/block/")
        return
    source = TEXTURE_DIR / "warped_wart_block.png"
    helper = ROOT / "assets" / "textures" / "generate_atlas.py"
    if not source.is_file() or not helper.is_file():
        fail("nether_wart_block.png is missing and cannot be generated "
             "(needs nether/assets/textures/block/warped_wart_block.png and "
             "assets/textures/generate_atlas.py)")
    spec = importlib.util.spec_from_file_location("project_png_tools", helper)
    png = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(png)
    rows = png.read_rgba_png(source)
    width = len(rows[0]) // 4
    shifted = []
    for row in rows:
        out = bytearray(len(row))
        for x in range(width):
            r, g, b, a = row[x * 4:x * 4 + 4]
            hue, saturation, value = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            nr, ng, nb = colorsys.hsv_to_rgb((hue + 0.53) % 1.0, saturation, value)
            out[x * 4:x * 4 + 4] = bytes((round(nr * 255), round(ng * 255),
                                          round(nb * 255), a))
        shifted.append(out)
    png.write_png(target, shifted, width)
    print("generated nether_wart_block.png (hue-shifted warped_wart_block.png)")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    world_cpp = ROOT / "nether" / "NetherWorld.cpp"
    world_text = world_cpp.read_text() if world_cpp.is_file() else ""
    if "warpedForestWeight" not in world_text or "atmosphereAt" not in world_text:
        fail("apply_nether_warped.py and apply_nether_fog.py (and the scripts before "
             "them) must be applied first")
    targets = all_targets()
    existing = [r for r in targets
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    groups = dict(PATCHES)
    if (ROOT / "nether" / "NetherSound.cpp").is_file():
        groups.update(OPTIONAL_PATCHES)
    for relative, replacements in groups.items():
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

    for relative, replacements in SOFT_PATCHES.items():
        path = ROOT / relative
        text = path.read_text() if path.is_file() else ""
        if all(text.count(old) == 1 for old, _ in replacements):
            for old, new in replacements:
                text = text.replace(old, new)
            results[relative] = text
        else:
            print(f"WARNING: {relative} differs from what this script expects: "
                  f"{SOFT_NOTES[relative]} (everything else is applied).")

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
    make_wart_block()

    for relative, content in results.items():
        path = ROOT / relative
        path.with_name(path.name + SUFFIX).write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")

    print("\nDone. Rebuild and test; crimson forests are red and the fog is deep red-purple.")
    print("To undo: python3 apply_nether_crimson.py --restore")


if __name__ == "__main__":
    main()
