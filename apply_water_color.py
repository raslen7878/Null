#!/usr/bin/env python3
"""WATER_COLOR: brighter, Minecraft-like water colour + LOD water at the same height.

  * generate_atlas.py : water_still/water_flow are grey (average ~177/255) and were multiplied
    by the blue tint, which made the water dark navy. The grey is now normalised so its
    average is ~240 before tinting (the pattern stays, the colour gets Minecraft's blue),
    and the alpha goes from 190 to 175.
  * src/Chunk.hpp : far (LOD) water used a full-height block, so it stuck up above the
    near water. It now has the same height (14/16) and no step to the lower neighbours.

Idempotent. Backups: <file>.before_water_color
Run from the project root, then:  python3 generate_atlas.py   (or your usual atlas step)
and rebuild.
"""
import sys
from pathlib import Path

MARK = "WATER_COLOR"
HELPER = '''

# WATER_COLOR: normalise the grey so that the tint gives Minecraft's blue (not dark navy)
WATER_TARGET_GREY = 240


def _water_grey_scale(frame_rows):
    total = count = 0
    for row in frame_rows:
        for i in range(0, len(row), 4):
            total += row[i]
            count += 1
    return (WATER_TARGET_GREY / (total / count)) if count and total else 1.0


def _water_channel(value, scale, channel):
    return min(255, int(value * scale)) * WATER_TINT[channel] // 255

'''


def root():
    for c in (Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent, Path.cwd()):
        if (c / "src" / "Chunk.hpp").exists():
            return c
    sys.exit("Run from the project root (src/Chunk.hpp not found).")


def find_atlas(r):
    for p in (r / "generate_atlas.py", r / "tools" / "generate_atlas.py",
              r / "assets" / "textures" / "generate_atlas.py"):
        if p.exists():
            return p
    for p in r.rglob("generate_atlas.py"):
        if "build" not in p.parts:
            return p
    sys.exit("generate_atlas.py not found.")


def sub(text, old, new, count, what):
    if text.count(old) != count:
        raise ValueError(f"{what}: expected {count} match(es), found {text.count(old)}")
    return text.replace(old, new)


def patch_atlas(t):
    if "_water_grey_scale" in t:
        return None
    t = sub(t, "WATER_ALPHA = 190\n", "WATER_ALPHA = 175\n" + HELPER, 1, "alpha")
    # prepare_tile
    t = sub(t,
        "    out_rows = []\n    for row in rows:\n        out = bytearray(row)\n"
        "        for i in range(0, len(out), 4):\n            for channel in range(3):\n"
        "                out[i + channel] = out[i + channel] * WATER_TINT[channel] // 255\n",
        "    scale = _water_grey_scale(rows)\n    out_rows = []\n    for row in rows:\n"
        "        out = bytearray(row)\n        for i in range(0, len(out), 4):\n"
        "            for channel in range(3):\n"
        "                out[i + channel] = _water_channel(out[i + channel], scale, channel)\n",
        1, "prepare_tile")
    # the two frame writers
    t = sub(t,
        "            tinted = []\n            for row in frame:\n                new_row = bytearray(row)\n"
        "                for i in range(0, len(new_row), 4):\n                    for channel in range(3):\n"
        "                        new_row[i + channel] = (new_row[i + channel]\n"
        "                                                * WATER_TINT[channel] // 255)\n",
        "            tinted = []\n            scale = _water_grey_scale(frame)\n            for row in frame:\n"
        "                new_row = bytearray(row)\n                for i in range(0, len(new_row), 4):\n"
        "                    for channel in range(3):\n"
        "                        new_row[i + channel] = _water_channel(new_row[i + channel], scale, channel)\n",
        2, "frame writers")
    return t


LOD_OLD = """                addSurfaceFace(topFace, static_cast<float>(topY - 1), 1.0f);
"""
LOD_NEW = """                // WATER_COLOR: far water sits at the same 14/16 height as the near water
                const bool lodWater = surface.block == Block::Water;
                const float lodWaterDrop = lodWater ? 1.0f - waterSurfaceHeight(Block::Water) : 0.0f;
                addSurfaceFace(topFace, static_cast<float>(topY - 1), 1.0f - lodWaterDrop);
"""
LOD_SIDE_OLD = """                    addSurfaceFace(face, static_cast<float>(neighbor.height),
                                   static_cast<float>(topY - neighbor.height));
"""
LOD_SIDE_NEW = """                    addSurfaceFace(face, static_cast<float>(neighbor.height),
                                   static_cast<float>(topY - neighbor.height) - lodWaterDrop);
"""


def patch_hpp(t):
    if "WATER_COLOR" in t:
        return None
    t = sub(t, LOD_OLD, LOD_NEW, 1, "LOD top")
    t = sub(t, LOD_SIDE_OLD, LOD_SIDE_NEW, 1, "LOD side")
    return t


def main():
    r = root()
    jobs = [(find_atlas(r), patch_atlas), (r / "src" / "Chunk.hpp", patch_hpp)]
    out = []
    try:
        for path, fn in jobs:
            old = path.read_text(encoding="utf-8")
            new = fn(old)
            out.append((path, old, new))
    except ValueError as e:
        sys.exit(f"{MARK}: nothing changed. {e}")
    if all(n is None for _, _, n in out):
        print(f"{MARK}: already applied.")
        return
    for path, old, new in out:
        if new is None:
            continue
        b = path.with_name(path.name + ".before_water_color")
        if not b.exists():
            b.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"{MARK}: patched {path.relative_to(r)}")
    print("Now: regenerate the atlas (python3 assets/textures/generate_atlas.py), then cmake --build build")


main()
