#!/usr/bin/env python3
"""Nether soul fire animation: the flame flickers through the frames of soul_fire_0.png.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_fossils.py and apply_nether_soulfire.py:

    python3 apply_nether_soulfire_anim.py            # apply
    python3 apply_nether_soulfire_anim.py --restore  # undo, using the .before_nether_soulfire_anim backups

How it works
  The atlas is a static image, so every frame of the strip becomes its own tile at the END of
  the atlas (after the destroy stages): SoulFireFrame0 .. SoulFireFrameN-1. TextureTile::SoulFire
  stays valid (it is frame 0). Soul fire vertices carry the tint marker 3.0 (plants carry 2.0);
  the fragment shader sees it and moves the texture coordinates by whole tiles to the current
  frame. Nothing is re-meshed or re-uploaded while the fire animates.
  The frame count and the speed are read from nether/assets/textures/block/soul_fire_0.png
  (height / width) and soul_fire_0.png.mcmeta ("frametime" in ticks, 20 ticks per second;
  1 tick if missing) and written into the generated code. At most 32 frames are used.

What it changes
  nether/NetherTextureAtlas.hpp  frame tiles, SoulFireFrameCount / SoulFireFrameBase /
                                 SoulFireFramesPerSecond
  nether/generate_atlas.py       the frames are cut out of the strip (path "...png#frame")
  nether/NetherGame.cpp          soul fire gets tint marker 3.0; the fragment shader animates
                                 it; 4 new uniforms (animTime, fireFps, fireBase, fireFrames,
                                 atlasTiles)
  tests/NetherWorldTests.cpp     the frame tiles are consecutive and SoulFire is frame 0
Every changed file is first copied to <file>.before_nether_soulfire_anim.
"""

import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_soulfire_anim"
TEXTURE = ROOT / "nether" / "assets" / "textures" / "block" / "soul_fire_0.png"
MAX_FRAMES = 32


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def read_animation():
    """Returns (frames, frames_per_second, note)."""
    if not TEXTURE.is_file():
        fail(f"missing texture: {TEXTURE.relative_to(ROOT)}")
    header = TEXTURE.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        fail("soul_fire_0.png is not a PNG file")
    width, height = struct.unpack(">II", header[16:24])
    note = ""
    if width == 0 or height % width != 0:
        frames = 1
        note = f"soul_fire_0.png is {width}x{height}, not a strip of square frames: no animation"
    else:
        frames = height // width
    if frames > MAX_FRAMES:
        note = f"the strip has {frames} frames: only the first {MAX_FRAMES} are used"
        frames = MAX_FRAMES
    frametime = 1
    meta = TEXTURE.with_name(TEXTURE.name + ".mcmeta")
    if meta.is_file():
        try:
            animation = json.loads(meta.read_text()).get("animation", {})
            frametime = max(1, int(animation.get("frametime", 1)))
        except (ValueError, TypeError, AttributeError):
            note += " (could not read soul_fire_0.png.mcmeta: using 1 tick per frame)"
    return frames, 20.0 / frametime, note


def build_patches(frames, fps):
    enum_frames = "    SoulFireFrame0,\n    SoulFire = SoulFireFrame0,\n" + "".join(
        f"    SoulFireFrame{i},\n" for i in range(1, frames))
    fps_text = f"{fps:.2f}f"
    return {
        'nether/NetherTextureAtlas.hpp': [
            (r'''    SoulFire,
    DestroyStage0,''',
             r'''    DestroyStage0,'''),
            (r'''    DestroyStage9,
    Count
''',
             "    DestroyStage9,\n" + enum_frames + "    Count\n"),
            (r'''inline TextureTile textureForBlock(Block block) {''',
             "// Soul fire is animated: its frames are consecutive tiles at the end of the atlas.\n"
             "inline constexpr int SoulFireFrameCount = %d;\n"
             "inline constexpr int SoulFireFrameBase =\n"
             "    static_cast<int>(TextureTile::SoulFireFrame0);\n"
             "inline constexpr float SoulFireFramesPerSecond = %s;\n"
             "\n"
             "inline TextureTile textureForBlock(Block block) {" % (frames, fps_text)),
        ],
        'nether/generate_atlas.py': [
            (r'''    ("block/soul_fire_0.png", "Soul fire (first animation frame)"),
''',
             ''),
            (r'''    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
)''',
             r'''    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
    # Soul fire animation: one tile per frame of the strip ("#frame" picks the frame).
    *( (f"block/soul_fire_0.png#{frame}", f"Soul fire frame {frame}")
       for frame in range(%d) ),
)''' % frames),
            (r'''    for tile_index, (relative_path, label) in enumerate(TEXTURES):
        source_path = TEXTURE_DIR / relative_path
''',
             r'''    for tile_index, (relative_path, label) in enumerate(TEXTURES):
        relative_path, _, frame_text = relative_path.partition("#")
        frame_index = int(frame_text) if frame_text else 0
        source_path = TEXTURE_DIR / relative_path
'''),
            (r'''            # Animated textures are a vertical strip of frames: keep the first.
            source = source[:source_width]
''',
             r'''            # Animated textures are a vertical strip of frames: keep the wanted one
            # (the first unless the path says "#frame").
            first_row = min(frame_index * source_width, len(source) - source_width)
            source = source[first_row:first_row + source_width]
'''),
        ],
        'nether/NetherGame.cpp': [
            (r'''void appendPlantVertices(std::vector<Vertex>& vertices, int x, int y,
                         int z, int tileIndex) {''',
             r'''void appendPlantVertices(std::vector<Vertex>& vertices, int x, int y,
                         int z, int tileIndex, float marker = 2.0f) {'''),
            (r'''                                u, v, 2.0f, 2.0f, 2.0f});  // tint above 1: plant marker''',
             r'''                                u, v, marker, marker, marker});  // tint above 1: plant (3: animated soul fire)'''),
            (r'''                    appendPlantVertices(vertices, originX + x, y, originZ + z,
                                        static_cast<int>(tile));''',
             r'''                    appendPlantVertices(vertices, originX + x, y, originZ + z,
                                        static_cast<int>(tile),
                                        block == nether::Block::SoulFire ? 3.0f : 2.0f);'''),
            (r'''uniform int useTexture;
out vec4 color;
void main() {
    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
''',
             r'''uniform int useTexture;
uniform float animTime;
uniform float fireFps;
uniform int fireBase;
uniform int fireFrames;
uniform ivec2 atlasTiles;
out vec4 color;
void main() {
    vec2 uv = textureUv;
    // Soul fire (tint marker 3.0) steps through its frame tiles, which follow each
    // other in the atlas, by moving the texture coordinates by whole tiles.
    if (vertexTint.r > 2.5 && fireFrames > 1) {
        int tile = fireBase + int(floor(animTime * fireFps)) % fireFrames;
        uv += vec2(float(tile % atlasTiles.x - fireBase % atlasTiles.x) / float(atlasTiles.x),
                   float(tile / atlasTiles.x - fireBase / atlasTiles.x) / float(atlasTiles.y));
    }
    vec4 texel = useTexture == 1 ? texture(atlas, uv) : vec4(1.0);
'''),
            (r'''    vec3 tintColor = cutout ? vec3(0.95) : vertexTint;''',
             r'''    vec3 tintColor = cutout ? vec3(vertexTint.r > 2.5 ? 1.0 : 0.95) : vertexTint;'''),
            (r'''        glUniform1i(glGetUniformLocation(program, "atlas"), 0);
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
''',
             r'''        glUniform1i(glGetUniformLocation(program, "atlas"), 0);
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glUniform1f(glGetUniformLocation(program, "animTime"),
                    static_cast<float>(currentTime));
        glUniform1f(glGetUniformLocation(program, "fireFps"),
                    nether::SoulFireFramesPerSecond);
        glUniform1i(glGetUniformLocation(program, "fireBase"), nether::SoulFireFrameBase);
        glUniform1i(glGetUniformLocation(program, "fireFrames"),
                    nether::SoulFireFrameCount);
        glUniform2i(glGetUniformLocation(program, "atlasTiles"),
                    nether::TextureAtlasColumns, nether::TextureAtlasRows);
'''),
        ],
        'tests/NetherWorldTests.cpp': [
            (r'''    return passed ? 0 : 1;
}
''',
             r'''    passed &= expect(nether::SoulFireFrameCount >= 1
                     && nether::SoulFireFramesPerSecond > 0.0f
                     && nether::TextureTile::SoulFire == nether::TextureTile::SoulFireFrame0
                     && nether::SoulFireFrameBase
                         == static_cast<int>(nether::TextureTile::SoulFire)
                     && nether::SoulFireFrameBase + nether::SoulFireFrameCount
                         == static_cast<int>(nether::TextureTile::Count),
                     "soul fire frames are consecutive tiles at the end of the atlas");
    return passed ? 0 : 1;
}
'''),
        ],
    }


def restore(names):
    restored = 0
    for relative in names:
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    print(f"Done: {restored} file(s) restored.")


def main():
    names = ['nether/NetherTextureAtlas.hpp', 'nether/generate_atlas.py',
             'nether/NetherGame.cpp', 'tests/NetherWorldTests.cpp']
    if "--restore" in sys.argv:
        restore(names)
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    atlas_header = ROOT / "nether" / "NetherTextureAtlas.hpp"
    if not atlas_header.is_file():
        fail("missing nether/NetherTextureAtlas.hpp")
    atlas_text = atlas_header.read_text()
    if "SoulFire," not in atlas_text:
        fail("apply_nether_fossils.py and apply_nether_soulfire.py must be applied first")
    if "SoulFireFrame0" in atlas_text:
        fail("this looks applied already (SoulFireFrame0 exists). Use --restore first to redo it.")
    existing = [r for r in names if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    frames, fps, note = read_animation()
    patches = build_patches(frames, fps)

    results = {}
    for relative, replacements in patches.items():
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

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    print(f"\nsoul fire: {frames} frame(s) at {fps:.1f} frames per second")
    if note:
        print("note: " + note)
    print("Done. Rebuild (the atlas regenerates: it gets taller) and test; the blue flames flicker now.")
    print("To undo: python3 apply_nether_soulfire_anim.py --restore")


if __name__ == "__main__":
    main()
