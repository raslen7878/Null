#!/usr/bin/env python3
"""REDSTONE_DUST_SHAPE: redstone dust drawn like Minecraft - a flat picture on the floor (no thick bars):
a cross/dot in the middle, a line towards every connected side (a single side is extended to the opposite one,
a straight line has no dot), colour from dark red (power 0) to bright red (power 15) through the vertex tint.
 * 3 new block tiles 601..603: blocks/redstone_dust_dot.png, redstone_dust_line0.png, redstone_dust_line1.png
 * Chunk.hpp (TextureTile enum), TextureAtlas.cpp (runtime patch), generate_atlas.py (static atlas)
 * Chunk.cpp: addRedstoneDust rewritten.
The three pictures are copied from the Minecraft assets when you pass  --from <folder>  (searched recursively);
if they are already in assets/textures/blocks they are used; otherwise simple white placeholder pictures are made.
Afterwards run  python3 assets/textures/generate_atlas.py  and cbuild.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_DUST_SHAPE).
Backups: *.before_dust_shape"""
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

MARK = "REDSTONE_DUST_SHAPE"
DRY = "--dry-run" in sys.argv
FILES = [("redstone_dust_dot.png", "DustDotTexture", "Redstone dust dot"),
         ("redstone_dust_line0.png", "DustLine0Texture", "Redstone dust line 0"),
         ("redstone_dust_line1.png", "DustLine1Texture", "Redstone dust line 1")]
FIRST_TILE = 601


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == folder]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_hpp(t):
    m = list(re.finditer(r"(DaylightSensorInvertedTopTexture)(\s*\n\};)", t))
    if len(m) != 1:
        raise ValueError("TextureTile enum end (DaylightSensorInvertedTopTexture) not found exactly once")
    names = ", ".join(n for _, n, _ in FILES)
    return (t[:m[0].end(1)] + f",\n    // {MARK}: tiles {FIRST_TILE}..{FIRST_TILE + 2}\n    {names}" + t[m[0].start(2):])


NEW_DUST = f'''// {MARK}: one flat quad just above the floor. arm: -1 = the whole block (dot picture),
// 0 north, 1 east, 2 south, 3 west = the half of the block towards that side (line picture).
static void addDustQuad(std::vector<float>& vertices, int worldX, int y, int worldZ,
                        float x0, float z0, float x1, float z1, int arm,
                        TextureTile tile, const float* tint) {{
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float cornerX[4] = {{x0, x0, x1, x1}};
    const float cornerZ[4] = {{z1, z0, z0, z1}};
    constexpr int order[6] = {{0, 1, 2, 2, 3, 0}};
    for (int k : order) {{
        const float x = cornerX[k];
        const float z = cornerZ[k];
        float tu = x;
        float tv = 1.0f - z;
        if (arm == 0) {{ tu = x; tv = z; }}
        else if (arm == 2) {{ tu = x; tv = 1.0f - z; }}
        else if (arm == 1) {{ tu = z; tv = 1.0f - x; }}
        else if (arm == 3) {{ tu = z; tv = x; }}
        vertices.insert(vertices.end(), {{
            static_cast<float>(worldX) + x,
            static_cast<float>(y) + 0.015f,
            static_cast<float>(worldZ) + z,
            uv.u0 + (uv.u1 - uv.u0) * tu,
            uv.vBottom + (uv.vTop - uv.vBottom) * tv,
            1.0f,
            tint[0], tint[1], tint[2], 1.0f
        }});
    }}
}}

void Chunk::addRedstoneDust(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            int connections, int strength) {{
    // Vanilla colour: dark red when unpowered, bright red at 15.
    const float s = static_cast<float>(strength) / 15.0f;
    const auto clamp01 = [](float v) {{ return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v); }};
    const float tint[4] = {{clamp01(s * 0.6f + (strength > 0 ? 0.4f : 0.3f)),
                           clamp01(s * s * 0.7f - 0.5f), clamp01(s * s * 0.6f - 0.7f), 1.0f}};
    int sides = connections & 15;   // 1 north, 2 east, 4 south, 8 west
    const bool single = sides != 0 && (sides & (sides - 1)) == 0;
    if (single) sides |= ((sides << 2) | (sides >> 2)) & 15;   // a lone arm continues to the other side
    const bool straight = sides != 0 && ((sides & 10) == 0 || (sides & 5) == 0);
    if (!straight) {{
        addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 1.0f, 1.0f, -1,
                    TextureTile::DustDotTexture, tint);
    }}
    if (sides & 1) addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 1.0f, 0.5f, 0, TextureTile::DustLine0Texture, tint);
    if (sides & 2) addDustQuad(vertices, worldX, y, worldZ, 0.5f, 0.0f, 1.0f, 1.0f, 1, TextureTile::DustLine0Texture, tint);
    if (sides & 4) addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.5f, 1.0f, 1.0f, 2, TextureTile::DustLine1Texture, tint);
    if (sides & 8) addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.5f, 1.0f, 3, TextureTile::DustLine1Texture, tint);
}}
'''


def t_cpp(t):
    m = list(re.finditer(r"void Chunk::addRedstoneDust\(.*?\n\}\n", t, re.S))
    if len(m) != 1:
        raise ValueError("addRedstoneDust not found exactly once")
    return t[:m[0].start()] + NEW_DUST + t[m[0].end():]


def t_atlas(t):
    entries = ",".join(f'{{{FIRST_TILE + i},"{f}"}}' for i, (f, _, _) in enumerate(FILES))
    block = (f"    {{   // {MARK}: dust pictures, tiles {FIRST_TILE}..{FIRST_TILE + 2}\n"
             f"        static_assert(static_cast<int>(TextureTile::DustDotTexture) == {FIRST_TILE}\n"
             f"                      && static_cast<int>(TextureTile::DustLine1Texture) == {FIRST_TILE + 2},\n"
             f'                      "Dust tile indices must match generate_atlas.py");\n'
             f"        static_assert({FIRST_TILE + 2} < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
             f'                      "Dust textures exceed the block atlas");\n'
             f"        constexpr std::array<std::pair<int, const char*>, {len(FILES)}> dustFiles{{{{\n"
             f"            {entries}\n"
             f"        }}}};\n"
             f"        for (const auto& entry : dustFiles) {{\n"
             f"            LoadedImage tile;\n"
             f"            const auto path = directory / entry.second;\n"
             f"            if (!loadPngRgba(path.string(), tile)\n"
             f"                || !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,\n"
             f"                                  TextureAtlasLayout::BlockPadding,\n"
             f"                                  TextureAtlasLayout::BlockColumns)) {{\n"
             f"                std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
             f"            }}\n"
             f"        }}\n"
             f"    }}\n")
    return rep(t, "    return true;\n}\n\nbool patchUiAtlas(", block + "    return true;\n}\n\nbool patchUiAtlas(",
               "TextureAtlas.cpp patchBlockAtlas end")


def t_generator(t):
    lines = "".join(f'    ({FIRST_TILE + i}, "blocks/{f}", "{label}"),\n' for i, (f, _, label) in enumerate(FILES))
    m = list(re.finditer(r'    \(599, "blocks/daylight_detector_side\.png", "[^"]*"\),\n', t))
    if len(m) != 1:
        raise ValueError("generate_atlas.py: tuple 599 (daylight detector side) not found exactly once")
    return t[:m[0].end()] + f"    # {MARK}\n" + lines + t[m[0].end():]


def png(path, pixels):
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in pixels)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def placeholder(name):
    clear = (0, 0, 0, 0)
    rows = []
    for yy in range(16):
        row = []
        for xx in range(16):
            shade = 255 - ((xx * 7 + yy * 13) % 4) * 18
            px = (shade, shade, shade, 255)
            if name.endswith("dot.png"):
                on = (6 <= xx <= 9 and 6 <= yy <= 9) or (7 <= xx <= 8 and 3 <= yy <= 12) \
                    or (7 <= yy <= 8 and 3 <= xx <= 12)
            else:
                on = 6 <= xx <= 9
            row.append(px if on else clear)
        rows.append(row)
    return rows


def prepare_pictures(blocks):
    src_dir = None
    if "--from" in sys.argv:
        i = sys.argv.index("--from")
        if i + 1 >= len(sys.argv):
            die("--from needs a folder.")
        src_dir = Path(sys.argv[i + 1]).expanduser()
        if not src_dir.is_dir():
            die(f"--from folder not found: {src_dir}")
    notes = []
    for f, _, _ in FILES:
        target = blocks / f
        found = next(iter(src_dir.rglob(f)), None) if src_dir else None
        if found:
            notes.append(f"{f}: copied from {found}")
            if not DRY:
                shutil.copyfile(found, target)
        elif target.exists():
            notes.append(f"{f}: already in {blocks}")
        else:
            notes.append(f"{f}: placeholder made (pass --from <Minecraft textures folder> for the real picture)")
            if not DRY:
                png(target, placeholder(f))
    return notes


def main():
    plan = [(locate("Chunk.hpp", "src"), t_hpp), (locate("Chunk.cpp", "src"), t_cpp),
            (locate("TextureAtlas.cpp", "src"), t_atlas), (locate("generate_atlas.py", "textures"), t_generator)]
    blocks = Path.cwd() / "assets" / "textures" / "blocks"
    if not blocks.is_dir():
        die(f"{blocks} not found - run from the project root.")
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
        die("Partly applied already - restore the *.before_dust_shape files first.")
    for note in prepare_pictures(blocks):
        print("picture:", note)
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_dust_shape")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Now run: python3 assets/textures/generate_atlas.py  and  cbuild.")


main()
