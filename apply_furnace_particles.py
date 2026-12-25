#!/usr/bin/env python3
"""FURNACE_FX: flame and smoke at the front of a lit furnace (like vanilla).

Every half second main.cpp looks for Block::LitFurnace within 8 blocks of the player (like it
already does for fires). For each one, 10 times a second a small flame (flame.png) and some
smoke (big_smoke_*) appear on the front face, in its lower 6/16, as in Minecraft.

The front side is not guessed: it is read from Chunk::textureForBlock (the face that carries
the lit-front texture), so it follows wherever your furnace front is drawn.

It assumes the furnace manager swaps Block::Furnace <-> Block::LitFurnace while it smelts (the
two blocks exist, but I could not read Furnace.hpp). No new PNG is needed. Edits src/main.cpp
only (backup: main.cpp.before_furnace_particles).

Run it AFTER apply_mob_poof.py (it uses the big smoke of the explosion script).

Usage (from the project root):
    python3 apply_furnace_particles.py
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_furnace_particles"
MARKER = "FURNACE_FX"
REQUIRES = "EXPLOSION_FX"
ANCHOR = "// SNOW_WEATHER: snow comes and goes; it fades in and out."

BLOCK = '''// FURNACE_FX: a lit furnace shows a small flame and some smoke at its front, like vanilla.
            {
                static float furnaceScanTimer = 0.0f;
                static float furnaceSpawnTimer = 0.0f;
                static std::vector<Vec3> litFurnaces;
                static int furnaceFrontX = 0;
                static int furnaceFrontZ = 1;
                static bool furnaceFrontKnown = false;
                if (!furnaceFrontKnown) {
                    // Which side of the block carries the lit-front texture? (fixed per block)
                    furnaceFrontKnown = true;
                    constexpr int sideFaces[4] = {
                        static_cast<int>(BlockFace::Left), static_cast<int>(BlockFace::Right),
                        static_cast<int>(BlockFace::Back), static_cast<int>(BlockFace::Front)};
                    constexpr int sideNormals[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
                    for (int side = 0; side < 4; ++side) {
                        const TextureTile tile =
                            Chunk::textureForBlock(Block::LitFurnace, sideFaces[side]);
                        if (tile == TextureTile::FurnaceFrontOn || tile == TextureTile::FurnaceFront) {
                            furnaceFrontX = sideNormals[side][0];
                            furnaceFrontZ = sideNormals[side][1];
                            break;
                        }
                    }
                }
                furnaceScanTimer -= deltaTime;
                if (furnaceScanTimer <= 0.0f) {
                    furnaceScanTimer = 0.5f;
                    litFurnaces.clear();
                    const int baseX = static_cast<int>(std::floor(eye.x));
                    const int baseY = static_cast<int>(std::floor(eye.y));
                    const int baseZ = static_cast<int>(std::floor(eye.z));
                    for (int dz = -8; dz <= 8 && litFurnaces.size() < 10; ++dz) {
                        for (int dx = -8; dx <= 8 && litFurnaces.size() < 10; ++dx) {
                            for (int dy = -4; dy <= 4 && litFurnaces.size() < 10; ++dy) {
                                Block block = Block::Air;
                                if (blockAt(baseX + dx, baseY + dy, baseZ + dz, block)
                                    && block == Block::LitFurnace) {
                                    litFurnaces.push_back(Vec3{static_cast<float>(baseX + dx),
                                        static_cast<float>(baseY + dy),
                                        static_cast<float>(baseZ + dz)});
                                }
                            }
                        }
                    }
                }
                furnaceSpawnTimer -= deltaTime;
                if (furnaceSpawnTimer <= 0.0f) {
                    furnaceSpawnTimer = 0.1f;
                    const float frontX = static_cast<float>(furnaceFrontX);
                    const float frontZ = static_cast<float>(furnaceFrontZ);
                    for (const Vec3& furnace : litFurnaces) {
                        const float along = (unit() - 0.5f) * 0.6f;   // across the front face
                        const float spawnX = furnace.x + 0.5f + frontX * 0.52f
                            + (furnaceFrontZ != 0 ? along : 0.0f);
                        const float spawnZ = furnace.z + 0.5f + frontZ * 0.52f
                            + (furnaceFrontX != 0 ? along : 0.0f);
                        const float low = furnace.y + unit() * 0.375f;   // lower 6/16 of the block
                        if (unit() < 0.7f) {
                            ambientParticles.spawn(AmbientParticleKind::Spark,
                                Vec3{spawnX, low, spawnZ},
                                Vec3{frontX * 0.15f, 0.15f + unit() * 0.25f, frontZ * 0.15f},
                                1.0f, 0.6f, 0.2f, 0.07f + unit() * 0.04f, 0.25f + unit() * 0.20f);
                        }
                        if (unit() < 0.5f) {
                            ambientParticles.spawn(AmbientParticleKind::BigSmoke,
                                Vec3{spawnX, low + 0.1f, spawnZ},
                                Vec3{frontX * 0.1f, 0.35f + unit() * 0.30f, frontZ * 0.1f},
                                0.60f, 0.60f, 0.60f, 0.14f + unit() * 0.08f, 0.9f + unit() * 0.7f);
                        }
                    }
                }
            }
            '''


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
    args = parser.parse_args()
    path = args.src / "main.cpp"
    if not path.is_file():
        sys.exit(f"Not found: {path} (run this from the project root or pass --src)")
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print(f"{path}: already patched, skipped")
        return
    if REQUIRES not in text:
        sys.exit("main.cpp has no EXPLOSION_FX changes: run apply_explosion_particles.py first.")
    count = text.count(ANCHOR)
    if count != 1:
        sys.exit(f"[anchor] expected exactly 1 match, found {count}. Nothing was written.")
    backup = path.with_name(path.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text.replace(ANCHOR, BLOCK + ANCHOR), encoding="utf-8")
    print(f"{path}: patched (backup {backup.name})")


if __name__ == "__main__":
    main()
