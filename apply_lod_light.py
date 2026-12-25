#!/usr/bin/env python3
"""The far (simplified) chunks use the light from the light engine, like the near ones:
shadow under trees and in caves, torch light, and the day / night brightness.

Needs apply_light_engine.py first.
Run from the project root:  python3 apply_lod_light.py          (apply)
                            python3 apply_lod_light.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = [p for p in Path("src").rglob("Chunk.hpp")]
if len(found) != 1:
    sys.exit("Run from the project root (src/Chunk.hpp not found).")
path = found[0]
backup = Path(str(path) + ".before_lod_light")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "LOD_LIGHT" in text:
    sys.exit("Already applied.")
if "LIGHT_ENGINE" not in text:
    sys.exit("Apply apply_light_engine.py first.")

EDITS = [
    ("                const int topFace = static_cast<int>(BlockFace::Top);\n"
     "                const auto addSurfaceFace = [&](int face, float faceY, float faceHeight) {\n",
     """                const int topFace = static_cast<int>(BlockFace::Top);
                // LOD_LIGHT: the light of the air above this group of columns
                float lodSky = 1.0f;
                float lodBlock = 0.0f;
                if (job.skyLight.size() == job.cache.size() &&
                    job.blockLight.size() == job.cache.size()) {
                    int bestSky = 0;
                    int bestBlock = 0;
                    const int lightY = std::min(topY, Height - 1);
                    for (int dz = 0; dz < LodStep; ++dz) {
                        for (int dx = 0; dx < LodStep; ++dx) {
                            const std::size_t at = cacheIndex(localX + dx, lightY, localZ + dz);
                            bestSky = std::max(bestSky, static_cast<int>(job.skyLight[at]));
                            bestBlock = std::max(bestBlock, static_cast<int>(job.blockLight[at]));
                        }
                    }
                    lodSky = static_cast<float>(bestSky) / 15.0f;
                    lodBlock = 8.0f * static_cast<float>(bestBlock);
                }
                const auto lodLight = [&](int face) {
                    constexpr float CaveFloor = 0.05f;
                    return topLight[face] * (CaveFloor + (1.0f - CaveFloor) * lodSky) + lodBlock;
                };
                const auto addSurfaceFace = [&](int face, float faceY, float faceHeight) {
"""),
    ("                               cachedTexture(surface.block, face), LodStep, faceHeight, LodStep,\n"
     "                               topLight[face], tint);\n",
     "                               cachedTexture(surface.block, face), LodStep, faceHeight, LodStep,\n"
     "                               lodLight(face), tint);\n"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:60]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
