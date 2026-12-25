#!/usr/bin/env python3
"""Nether Wastes upgrade.

Adds to the standalone Nether:
  - Ancient Debris: tiny rare veins buried at y 8..24, under the lava sea.
    Takes longer to mine; own break sounds (nether/assets/audio/blocks/ancient_debris).
  - Magma Block: patches along the lava shores of the Nether Wastes / Soul Sand
    Valleys. Glows. Uses the stone sounds. The spawn point never sits on it.
  - Blackstone blobs buried in the netherrack of the Nether Wastes.
  - Wart blocks (nether and warped) get their own sounds
    (nether/assets/audio/blocks/netherwart) instead of the stone fallback.
  - Tests updated for all of the above.

Run it from the project root:  python3 apply_nether_wastes.py
Every changed file is first copied to <file>.before_nether_wastes. Nothing is
written unless ALL patches match, so a failure leaves the project untouched.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP_SUFFIX = ".before_nether_wastes"

PATCHES = {}


def patch(path, label, old, new):
    PATCHES.setdefault(path, []).append((label, old, new))


# ---------------------------------------------------------------------------
# nether/NetherChunk.hpp
# ---------------------------------------------------------------------------
patch("nether/NetherChunk.hpp", "block enum",
"""    CrimsonFungus,
    CrimsonRoots
};
""",
"""    CrimsonFungus,
    CrimsonRoots,
    AncientDebris,
    MagmaBlock
};
""")

patch("nether/NetherChunk.hpp", "emitsLight + breakDurationFor",
"""inline bool emitsLight(Block block) {
    return block == Block::Glowstone || block == Block::Lava
        || block == Block::Shroomlight;
}
""",
"""inline bool emitsLight(Block block) {
    return block == Block::Glowstone || block == Block::Lava
        || block == Block::Shroomlight || block == Block::MagmaBlock;
}
// Seconds it takes to mine a block by hand. Plants break instantly.
inline float breakDurationFor(Block block) {
    if (isPlant(block)) return 0.0f;
    if (block == Block::AncientDebris) return 3.5f;
    return 0.9f;
}
""")

# ---------------------------------------------------------------------------
# nether/NetherTextureAtlas.hpp
# ---------------------------------------------------------------------------
patch("nether/NetherTextureAtlas.hpp", "tile enum",
"""    CrimsonRoots,
    DestroyStage0,
""",
"""    CrimsonRoots,
    AncientDebrisSide,
    AncientDebrisTop,
    Magma,
    DestroyStage0,
""")

patch("nether/NetherTextureAtlas.hpp", "textureForBlock cases",
"""    case Block::CrimsonRoots: return TextureTile::CrimsonRoots;
""",
"""    case Block::CrimsonRoots: return TextureTile::CrimsonRoots;
    case Block::AncientDebris: return TextureTile::AncientDebrisSide;
    case Block::MagmaBlock: return TextureTile::Magma;
""")

patch("nether/NetherTextureAtlas.hpp", "textureForBlockFace debris top",
"""    if (block == Block::CrimsonStem && topOrBottom) return TextureTile::CrimsonStemTop;
""",
"""    if (block == Block::CrimsonStem && topOrBottom) return TextureTile::CrimsonStemTop;
    if (block == Block::AncientDebris && topOrBottom) return TextureTile::AncientDebrisTop;
""")

# ---------------------------------------------------------------------------
# nether/generate_atlas.py  (order must match the TextureTile enum)
# ---------------------------------------------------------------------------
patch("nether/generate_atlas.py", "atlas textures",
"""    ("block/crimson_roots.png", "Crimson roots"),
""",
"""    ("block/crimson_roots.png", "Crimson roots"),
    ("block/ancient_debris_side.png", "Ancient debris side"),
    ("block/ancient_debris_top.png", "Ancient debris top and bottom"),
    ("block/magma.png", "Magma block (first animation frame)"),
""")

# ---------------------------------------------------------------------------
# nether/NetherWorld.cpp
# ---------------------------------------------------------------------------
patch("nether/NetherWorld.cpp", "ancient debris veins",
"""Block oreFor(std::uint64_t seed, int worldX, int y, int worldZ) {
    constexpr int VeinCell = 3;
""",
"""Block oreFor(std::uint64_t seed, int worldX, int y, int worldZ) {
    // Ancient debris: tiny, rare veins buried deep below the lava sea.
    if (y >= 8 && y <= 24) {
        const std::uint32_t debrisCell = blockHash(
            seed + 0xde5b15ULL, floorDivide(worldX, 2), floorDivide(y, 2),
            floorDivide(worldZ, 2));
        if (debrisCell % 90U == 0U
            && blockHash(seed + 0xde5b2ULL, worldX, y, worldZ) % 100U < 70U) {
            return Block::AncientDebris;
        }
    }
    constexpr int VeinCell = 3;
""")

patch("nether/NetherWorld.cpp", "wastes flag",
"""            const bool crimsonForest = biome == Biome::CrimsonForest;
""",
"""            const bool crimsonForest = biome == Biome::CrimsonForest;
            const bool wastes = biome == Biome::NetherWastes;
""")

patch("nether/NetherWorld.cpp", "blackstone blobs",
"""                    } else {
                        block = oreFor(seed, worldX, y, worldZ);
                    }
""",
"""                    } else {
                        block = oreFor(seed, worldX, y, worldZ);
                        // Nether Wastes: blobs of blackstone buried in the netherrack.
                        if (wastes && block == Block::Netherrack
                            && noise3(seed, static_cast<float>(worldX) / 6.5f,
                                      static_cast<float>(y) / 5.0f,
                                      static_cast<float>(worldZ) / 6.5f, 72U) > 0.52f) {
                            block = Block::Blackstone;
                        }
                    }
""")

patch("nether/NetherWorld.cpp", "magma along lava shores",
"""            for (int y = Chunk::Height - 3;
                 !valley && !deltas && !warpedForest && !crimsonForest
""",
"""            // Magma blocks along the lava shores of the Nether Wastes and the
            // Soul Sand Valleys.
            if (!deltas && !warpedForest && !crimsonForest
                && noise2(seed, static_cast<float>(worldX) / 8.0f,
                          static_cast<float>(worldZ) / 8.0f, 71U) > 0.34f) {
                for (int y = LavaSeaLevel - 4; y <= LavaSeaLevel + 2; ++y) {
                    if (chunk.get(localX, y, localZ) != Block::Netherrack) continue;
                    const Block above = chunk.get(localX, y + 1, localZ);
                    if (above == Block::Lava || above == Block::Air) {
                        chunk.set(localX, y, localZ, Block::MagmaBlock);
                    }
                }
            }
            for (int y = Chunk::Height - 3;
                 !valley && !deltas && !warpedForest && !crimsonForest
""")

patch("nether/NetherWorld.cpp", "spawn never on magma",
"""                            if (!isSolidBlock(ground) || ground == Block::Bedrock
""",
"""                            if (!isSolidBlock(ground) || ground == Block::Bedrock
                                || ground == Block::MagmaBlock
""")

# ---------------------------------------------------------------------------
# nether/NetherGame.cpp  (per-block mining time + crack overlay speed)
# ---------------------------------------------------------------------------
patch("nether/NetherGame.cpp", "break duration per block",
"""            const float BreakDuration = nether::isPlant(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z)) ? 0.0f : 0.9f;
""",
"""            const float BreakDuration = nether::breakDurationFor(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z));
""")

patch("nether/NetherGame.cpp", "crack overlay duration",
"""            constexpr float BreakDuration = 0.9f;
            crackStage = std::clamp(
""",
"""            const float BreakDuration = std::max(0.05f, nether::breakDurationFor(blockAt(
                chunks, application.breakTarget.x, application.breakTarget.y,
                application.breakTarget.z)));
            crackStage = std::clamp(
""")

# ---------------------------------------------------------------------------
# nether/NetherSound.hpp / NetherSound.cpp
# ---------------------------------------------------------------------------
patch("nether/NetherSound.hpp", "sound materials",
"""    WarpedFungus,
    Count
};
""",
"""    WarpedFungus,
    WartBlock,     // nether wart block and warped wart block
    AncientDebris, // only has break sounds, steps fall back to stone
    Count
};
""")

patch("nether/NetherSound.cpp", "block to sound material",
"""    case Block::Blackstone:
    case Block::WarpedWartBlock:
    case Block::NetherWartBlock:
    case Block::Shroomlight:
        material = SoundMaterial::Stone;
        return true;
""",
"""    case Block::Blackstone:
    case Block::MagmaBlock:
    case Block::Shroomlight:
        material = SoundMaterial::Stone;
        return true;
    case Block::WarpedWartBlock:
    case Block::NetherWartBlock:
        material = SoundMaterial::WartBlock;
        return true;
    case Block::AncientDebris:
        material = SoundMaterial::AncientDebris;
        return true;
""")

patch("nether/NetherSound.cpp", "sound sources",
"""        {SoundMaterial::Basalt, SoundEvent::Step, blocks / "basalt", "step"},
""",
"""        {SoundMaterial::Basalt, SoundEvent::Step, blocks / "basalt", "step"},
        {SoundMaterial::WartBlock, SoundEvent::Break, blocks / "netherwart", "break"},
        {SoundMaterial::WartBlock, SoundEvent::Step, blocks / "netherwart", "step"},
        {SoundMaterial::AncientDebris, SoundEvent::Break, blocks / "ancient_debris",
         "break"},
""")

# ---------------------------------------------------------------------------
# tests/NetherWorldTests.cpp
# ---------------------------------------------------------------------------
patch("tests/NetherWorldTests.cpp", "test flags",
"""    bool foundBlackstone = false;
    bool basaltOutsideDeltas = false;
""",
"""    bool foundBlackstone = false;
    bool foundWastesBlackstone = false;
    bool foundDebris = false;
    bool debrisOutOfRange = false;
    bool foundMagma = false;
    bool magmaOutOfRange = false;
    bool basaltOutsideDeltas = false;
""")

patch("tests/NetherWorldTests.cpp", "wastes column",
"""                    foundValley = foundValley || valley;
""",
"""                    const bool wastesColumn = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::NetherWastes;
                    foundValley = foundValley || valley;
""")

patch("tests/NetherWorldTests.cpp", "per block checks",
"""                        if (!deltas && (block == nether::Block::Basalt
                                        || block == nether::Block::Blackstone)) {
                            basaltOutsideDeltas = true;
                        }
""",
"""                        if (!deltas && block == nether::Block::Basalt) {
                            basaltOutsideDeltas = true;
                        }
                        if (block == nether::Block::Blackstone && wastesColumn) {
                            foundWastesBlackstone = true;
                        }
                        if (block == nether::Block::AncientDebris) {
                            foundDebris = true;
                            if (y < 8 || y > 24) debrisOutOfRange = true;
                        }
                        if (block == nether::Block::MagmaBlock) {
                            foundMagma = true;
                            if (y < nether::World::LavaSeaLevel - 4
                                || y > nether::World::LavaSeaLevel + 2) {
                                magmaOutOfRange = true;
                            }
                        }
""")

patch("tests/NetherWorldTests.cpp", "new world asserts",
"""    passed &= expect(!basaltOutsideDeltas,
                     "basalt and blackstone only appear inside Basalt Deltas");
""",
"""    passed &= expect(!basaltOutsideDeltas,
                     "basalt only appears inside Basalt Deltas");
    passed &= expect(foundWastesBlackstone,
                     "the Nether Wastes have blobs of blackstone");
    passed &= expect(foundDebris && !debrisOutOfRange,
                     "ancient debris generates only deep below the lava sea");
    passed &= expect(foundMagma && !magmaOutOfRange,
                     "magma blocks form along the lava shores");
""")

patch("tests/NetherWorldTests.cpp", "new block property asserts",
"""    return passed ? 0 : 1;
""",
"""    passed &= expect(nether::isSolidBlock(nether::Block::AncientDebris)
                     && nether::isSolidBlock(nether::Block::MagmaBlock)
                     && nether::emitsLight(nether::Block::MagmaBlock)
                     && nether::textureForBlock(nether::Block::MagmaBlock)
                         == nether::TextureTile::Magma
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 0)
                         == nether::TextureTile::AncientDebrisSide
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 2)
                         == nether::TextureTile::AncientDebrisTop
                     && nether::textureForBlockFace(nether::Block::AncientDebris, 3)
                         == nether::TextureTile::AncientDebrisTop
                     && nether::breakDurationFor(nether::Block::AncientDebris)
                         > nether::breakDurationFor(nether::Block::Netherrack)
                     && nether::breakDurationFor(nether::Block::WarpedRoots) == 0.0f,
                     "ancient debris and magma map to their textures and properties");
    return passed ? 0 : 1;
""")


def main():
    chunk_header = ROOT / "nether/NetherChunk.hpp"
    if chunk_header.is_file() and "AncientDebris" in chunk_header.read_text():
        print("Already applied: NetherChunk.hpp already has AncientDebris. Nothing to do.")
        return 0

    results = {}
    errors = []
    for relative, edits in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f"{relative}: file not found (run from the project root)")
            continue
        text = path.read_text()
        for label, old, new in edits:
            count = text.count(old)
            if count != 1:
                errors.append(
                    f"{relative} [{label}]: expected exactly 1 match, found {count}")
                continue
            text = text.replace(old, new, 1)
        results[path] = text

    if errors:
        print("Nothing was changed. Problems found:")
        for error in errors:
            print("  - " + error)
        return 1

    for path, text in results.items():
        backup = path.with_name(path.name + BACKUP_SUFFIX)
        if not backup.exists():
            backup.write_text(path.read_text())
        path.write_text(text)
        print(f"patched {path.relative_to(ROOT)}")

    print("\nDone. Rebuild and test:")
    print("  cmake --build build_nether -j && ctest --test-dir build_nether --output-on-failure")
    return 0


if __name__ == "__main__":
    sys.exit(main())
