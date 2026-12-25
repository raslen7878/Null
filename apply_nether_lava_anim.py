#!/usr/bin/env python3
"""NETHER_LAVA_ANIM: animated lava in the Nether (same look as the overworld lava).
 - nether/generate_atlas.py: appends 40 lava frame tiles to the Nether atlas, made from the 16xN strip
   nether/assets/textures/block/lava_still.png. Every frame is brightness-normalised (no "pulse") and a
   blended frame sits between two real frames (smooth, like the interpolated overworld lava).
 - NetherTextureAtlas.hpp: LavaFrame0 / LavaFrameCount / LavaFrameBase / LavaFramesPerSecond (appended at the END).
 - NetherGame.cpp: lava vertices carry tint marker 4.0, the shader steps through the lava frame tiles.
 - regenerates nether_atlas.png (the copies outside build/) with the patched generator.
Needs lava_still.png to be a vertical strip of frames (e.g. 16x320), not a single 16x16 picture.
Run from the project root. Options: --dry-run, --no-atlas (do not regenerate the png).
Idempotent (marker NETHER_LAVA_ANIM). Backups: *.before_nether_lava_anim"""
import struct
import subprocess
import sys
from pathlib import Path

MARK = "NETHER_LAVA_ANIM"
BACKUP = ".before_nether_lava_anim"
DRY = "--dry-run" in sys.argv
FRAMES = 40


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    die("src/main.cpp not found - run from the project root.")


def hits(root, name):
    return [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name]


def locate(root, name, must_contain=None):
    found = hits(root, name)
    if must_contain:
        found = [h for h in found if must_contain in h.parts]
    if len(found) != 1:
        die(f"{name}: {len(found)} candidates (expected 1).")
    return found[0]


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:80]!r}")


def rep(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


LAVA_FRAME_FN = '''

def lava_frame(source, width, step):   # NETHER_LAVA_ANIM
    """Frame `step` of the animation: even steps are real frames, odd steps blend two frames.
    All frames are scaled to the same average brightness so the lava does not pulse."""
    count = len(source) // width
    frames = [source[i * width:(i + 1) * width] for i in range(count)]

    def mean(frame):
        total = 0
        for row in frame:
            for x in range(width):
                total += row[x * 4] + row[x * 4 + 1] + row[x * 4 + 2]
        return total / (width * width * 3.0)

    means = [mean(frame) for frame in frames]
    target = sum(means) / len(means)

    def scaled(index):
        factor = target / means[index] if means[index] > 0 else 1.0
        rows = []
        for row in frames[index]:
            out = bytearray(row)
            for x in range(width):
                for c in range(3):
                    out[x * 4 + c] = min(255, int(round(row[x * 4 + c] * factor)))
            rows.append(out)
        return rows

    base = (step // 2) % count
    first = scaled(base)
    if step % 2 == 0:
        return first
    second = scaled((base + 1) % count)
    return [bytearray((a + b) // 2 for a, b in zip(r1, r2)) for r1, r2 in zip(first, second)]
'''


def t_generator(t):
    t = rep(t, '''       for frame in range(32) ),
)
''', f'''       for frame in range(32) ),
    # {MARK}: lava animation, {FRAMES} tiles (real frames and blended frames in between)
    *( (f"block/lava_still.png#lava{{step}}", f"Lava animation step {{step}}")
       for step in range({FRAMES}) ),
)
''', "generator TEXTURES")
    t = rep(t, "        frame_index = int(frame_text) if frame_text else 0\n",
            "        lava_step = int(frame_text[4:]) if frame_text.startswith(\"lava\") else None\n"
            "        frame_index = (int(frame_text) if frame_text and lava_step is None else 0)\n",
            "generator frame_index")
    t = rep(t, "        if len(source) > source_width:\n",
            "        if lava_step is not None and len(source) > source_width:\n"
            "            source = lava_frame(source, source_width, lava_step)\n"
            "        elif len(source) > source_width:\n", "generator strip")
    t = rep(t, "\n\ndef atlas_tools():", LAVA_FRAME_FN + "\n\ndef atlas_tools():", "generator def")
    return t


def t_atlas(t):
    t = rep(t, "enum class TextureTile : int {",
            f"inline constexpr int LavaFrameCount = {FRAMES};   // {MARK}\n\nenum class TextureTile : int {{",
            "atlas enum start")
    t = rep(t, "    SoulFireFrame31,\n    Count\n};",
            f"    SoulFireFrame31,\n    LavaFrame0,   // {MARK}: LavaFrameCount animation tiles start here\n"
            "    Count = LavaFrame0 + LavaFrameCount\n};", "atlas enum end")
    t = rep(t, "inline constexpr float SoulFireFramesPerSecond = 20.00f;\n",
            "inline constexpr float SoulFireFramesPerSecond = 20.00f;\n"
            f"inline constexpr int LavaFrameBase = static_cast<int>(TextureTile::LavaFrame0);   // {MARK}\n"
            "inline constexpr float LavaFramesPerSecond = 20.0f;\n", "atlas constants")
    return t


def t_game(t):
    t = rep(t, "uniform ivec2 atlasTiles;\n",
            "uniform ivec2 atlasTiles;\n"
            f"uniform int lavaBase;   // {MARK}\nuniform int lavaHome;\nuniform int lavaFrames;\nuniform float lavaFps;\n",
            "shader uniforms")
    t = rep(t, "    if (vertexTint.r > 2.5 && fireFrames > 1) {",
            f"    // {MARK}: lava (tint marker 4.0) steps through its frame tiles\n"
            "    bool lavaTile = vertexTint.r > 3.5;\n"
            "    if (lavaTile && lavaFrames > 1) {\n"
            "        int tile = lavaBase + int(floor(animTime * lavaFps)) % lavaFrames;\n"
            "        uv += vec2(float(tile % atlasTiles.x - lavaHome % atlasTiles.x) / float(atlasTiles.x),\n"
            "                   float(tile / atlasTiles.x - lavaHome / atlasTiles.x) / float(atlasTiles.y));\n"
            "    }\n"
            "    if (!lavaTile && vertexTint.r > 2.5 && fireFrames > 1) {", "shader fire branch")
    t = rep(t, "    bool cutout = vertexTint.r > 1.5;\n",
            "    bool cutout = vertexTint.r > 1.5 && !lavaTile;\n", "shader cutout")
    t = rep(t, "    vec3 tintColor = cutout ? vec3(vertexTint.r > 2.5 ? 1.0 : 0.95) : vertexTint;\n",
            "    vec3 tintColor = lavaTile ? vec3(1.0)\n"
            "        : (cutout ? vec3(vertexTint.r > 2.5 ? 1.0 : 0.95) : vertexTint);\n", "shader tint")
    t = rep(t, "                        const float light = nether::emitsLight(block)\n"
               "                            ? 1.0f : brightness[face];\n",
            f"                        const float light = nether::isLiquid(block) ? 4.0f   // {MARK}: lava marker\n"
            "                            : nether::emitsLight(block) ? 1.0f : brightness[face];\n", "mesher light")
    t = rep(t, '        glUniform2i(glGetUniformLocation(program, "atlasTiles"),\n'
               "                    nether::TextureAtlasColumns, nether::TextureAtlasRows);\n",
            '        glUniform2i(glGetUniformLocation(program, "atlasTiles"),\n'
            "                    nether::TextureAtlasColumns, nether::TextureAtlasRows);\n"
            f'        glUniform1i(glGetUniformLocation(program, "lavaBase"), nether::LavaFrameBase);   // {MARK}\n'
            '        glUniform1i(glGetUniformLocation(program, "lavaHome"),\n'
            "                    static_cast<int>(nether::TextureTile::Lava));\n"
            '        glUniform1i(glGetUniformLocation(program, "lavaFrames"), nether::LavaFrameCount);\n'
            '        glUniform1f(glGetUniformLocation(program, "lavaFps"), nether::LavaFramesPerSecond);\n',
            "uniform setup")
    return t


def png_size(path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


def main():
    root = find_root()
    generator = locate(root, "generate_atlas.py", "nether")
    atlas_hpp = locate(root, "NetherTextureAtlas.hpp")
    game = locate(root, "NetherGame.cpp")
    lava_png = generator.parent / "assets" / "textures" / "block" / "lava_still.png"
    if not lava_png.exists():
        die(f"{lava_png} not found.")
    size = png_size(lava_png)
    if size is None or size[1] < size[0] * 2:
        die(f"{lava_png} is {size[0]}x{size[1]} - it must be a vertical strip of frames (e.g. 16x320), "
            "not a single picture. Copy the animated lava_still.png (16x320) there first.")
    plan = [(generator, t_generator), (atlas_hpp, t_atlas), (game, t_game)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die(f"Partly applied already - restore the *{BACKUP} files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path.relative_to(root)}")
        if not DRY:
            bk = path.with_name(path.name + BACKUP)
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    if DRY:
        print(f"{MARK}: dry run only.")
        return
    atlases = hits(root, "nether_atlas.png")
    if "--no-atlas" in sys.argv or not atlases:
        print(f"{MARK}: code done. Now rebuild the atlas:  python3 {generator.relative_to(root)} --output <path>/nether_atlas.png")
        return
    for atlas in atlases:
        bk = atlas.with_name(atlas.name + BACKUP)
        if not bk.exists():
            bk.write_bytes(atlas.read_bytes())
        result = subprocess.run([sys.executable, str(generator), "--output", str(atlas)],
                                cwd=str(generator.parent), capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stdout[-400:], result.stderr[-800:])
            sys.exit(f"{MARK}: the code is patched but regenerating {atlas.relative_to(root)} failed "
                     f"(see above). Run {generator.relative_to(root)} yourself.")
        print(f"regenerated: {atlas.relative_to(root)}")
    print(f"{MARK}: done. Rebuild with cbuild.")


main()
