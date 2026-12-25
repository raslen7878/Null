#!/usr/bin/env python3
"""Swamp grass like Minecraft's SWAMP grass modifier: patches of #4C763C and #6A7039,
chosen by noise at (x * 0.0225, z * 0.0225) (below -0.1 = the darker one).

Run from the project root:  python3 apply_swamp_grass.py          (apply)
                            python3 apply_swamp_grass.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("World.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/World.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_swamp_grass")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

OLD = "                    const Rgb g = biomeGrassTint(biome);\n"
NEW = """                    Rgb g = biomeGrassTint(biome);
                    if (biome == BiomeType::Swamp || biome == BiomeType::MangroveSwamp) {
                        // SWAMP_GRASS: two colours in patches, like Minecraft's swamp modifier
                        const float worldX = static_cast<float>(chunk.x * ChunkSize + localX + dx);
                        const float worldZ = static_cast<float>(chunk.z * ChunkSize + localZ + dz);
                        g = perlin2(2345, worldX * 0.0225f, worldZ * 0.0225f) < -0.1f
                                ? Rgb{0.298f, 0.463f, 0.235f}  // #4C763C
                                : Rgb{0.416f, 0.439f, 0.224f}; // #6A7039
                    }
"""
text = path.read_text(encoding="utf-8")
if "SWAMP_GRASS" in text:
    sys.exit("Already applied.")
if text.count(OLD) != 1:
    sys.exit("Code not found. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path)
