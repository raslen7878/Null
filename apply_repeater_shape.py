#!/usr/bin/env python3
"""REDSTONE_REPEATER_SHAPE: repeater model like Minecraft instead of the old boxes with the whole picture squeezed on them.
 * a 2/16 high stone slab (stone texture on the sides),
 * the repeater picture (repeater.png / repeater_on.png) flat on top, rotated with the facing,
 * two small torches (2x2 pixels, 5 pixels tall, with the real torch picture: flame + stick): the fixed one near the
   output end and the adjustable one whose place follows the delay 1..4. Torches are lit when the repeater is powered.
Assumption: the top of repeater.png points to the OUTPUT side (the side of the facing). If your picture looks turned
by 180 degrees, tell me and I flip it.
Edits src/Chunk.cpp only (Chunk::addRedstoneRepeater is rewritten). Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_REPEATER_SHAPE). Backup Chunk.cpp.before_repeater_shape"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_REPEATER_SHAPE"
DRY = "--dry-run" in sys.argv

NEW = f'''// {MARK}: local frame of a repeater: a = across (0..1), t = along (0 = output edge, 1 = input edge).
static void repeaterLocalToWorld(int facing, float a, float t, float& x, float& z) {{
    switch (facing) {{
    case 1: x = 1.0f - t; z = a;        break;   // east
    case 2: x = 1.0f - a; z = 1.0f - t; break;   // south
    case 3: x = t;        z = 1.0f - a; break;   // west
    default: x = a;       z = t;        break;   // north
    }}
}}

static void repeaterWorldToLocal(int facing, float x, float z, float& a, float& t) {{
    switch (facing) {{
    case 1: a = z;        t = 1.0f - x; break;
    case 2: a = 1.0f - x; t = 1.0f - z; break;
    case 3: a = 1.0f - z; t = x;        break;
    default: a = x;       t = z;        break;
    }}
}}

// A 2 x 2 pixel torch whose picture is the middle of the torch tile (flame on top of the stick).
static void addRepeaterTorch(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             float centerX, float centerZ, TextureTile tile) {{
    constexpr float offsets[6][4][3] = {{
        {{{{0,0,0}},{{0,1,0}},{{0,1,1}},{{0,0,1}}}},
        {{{{1,0,1}},{{1,1,1}},{{1,1,0}},{{1,0,0}}}},
        {{{{0,1,1}},{{0,1,0}},{{1,1,0}},{{1,1,1}}}},
        {{{{0,0,0}},{{0,0,1}},{{1,0,1}},{{1,0,0}}}},
        {{{{1,0,0}},{{1,1,0}},{{0,1,0}},{{0,0,0}}}},
        {{{{0,0,1}},{{0,1,1}},{{1,1,1}},{{1,0,1}}}}
    }};
    constexpr int order[6] = {{0, 1, 2, 2, 3, 0}};
    constexpr float half = 1.0f / 16.0f;
    const float lo[3] = {{centerX - half, 0.125f, centerZ - half}};
    const float hi[3] = {{centerX + half, 0.4375f, centerZ + half}};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    for (int face = 0; face < 6; ++face) {{
        if (face == 3) continue;   // the bottom is hidden by the slab
        for (int corner : order) {{
            const float* o = offsets[face][corner];
            const float px = o[0] > 0.5f ? hi[0] : lo[0];
            const float py = o[1] > 0.5f ? hi[1] : lo[1];
            const float pz = o[2] > 0.5f ? hi[2] : lo[2];
            float across = 0.0f;
            float down = 0.0f;
            if (face == 2) {{ across = o[0]; down = o[2]; }}
            else {{
                across = face == 0 ? o[2] : face == 1 ? 1.0f - o[2] : face == 4 ? 1.0f - o[0] : o[0];
                down = o[1];
            }}
            const float tu = 0.4375f + 0.125f * across;
            const float tv = face == 2 ? 0.5625f + 0.0625f * (1.0f - down) : 0.3125f + 0.3125f * down;
            vertices.insert(vertices.end(), {{
                static_cast<float>(worldX) + px, static_cast<float>(y) + py, static_cast<float>(worldZ) + pz,
                uv.u0 + (uv.u1 - uv.u0) * tu, uv.vBottom + (uv.vTop - uv.vBottom) * tv,
                1.0f, WhiteTint[corner][0], WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]
            }});
        }}
    }}
}}

void Chunk::addRedstoneRepeater(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                Block state) {{
    const bool powered = redstone::repeaterPowered(state);
    const int facing = static_cast<int>(redstone::repeaterFacing(state)) & 3;
    const TextureTile tile = powered ? TextureTile::RepeaterLitTexture : TextureTile::RepeaterTexture;
    constexpr float slab = 0.125f;
    // slab: stone on the sides and underneath
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, slab, 1.0f,
                  Chunk::textureForBlock(Block::Stone, 0), 0.9f);
    // the repeater picture flat on top, its upper edge towards the output
    {{
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
        const float cornerX[4] = {{0.0f, 0.0f, 1.0f, 1.0f}};
        const float cornerZ[4] = {{1.0f, 0.0f, 0.0f, 1.0f}};
        constexpr int order[6] = {{0, 1, 2, 2, 3, 0}};
        for (int k : order) {{
            float a = 0.0f;
            float t = 0.0f;
            repeaterWorldToLocal(facing, cornerX[k], cornerZ[k], a, t);
            vertices.insert(vertices.end(), {{
                static_cast<float>(worldX) + cornerX[k], static_cast<float>(y) + slab + 0.001f,
                static_cast<float>(worldZ) + cornerZ[k],
                uv.u0 + (uv.u1 - uv.u0) * a, uv.vBottom + (uv.vTop - uv.vBottom) * (1.0f - t),
                0.95f, WhiteTint[k][0], WhiteTint[k][1], WhiteTint[k][2], WhiteTint[k][3]
            }});
        }}
    }}
    const TextureTile torch = powered ? TextureTile::RedstoneTorchLitTexture
                                      : TextureTile::RedstoneTorchOffTexture;
    float fixedX = 0.0f;
    float fixedZ = 0.0f;
    repeaterLocalToWorld(facing, 0.5f, 0.1875f, fixedX, fixedZ);
    addRepeaterTorch(vertices, worldX, y, worldZ, fixedX, fixedZ, torch);
    float movingX = 0.0f;
    float movingZ = 0.0f;
    const float along = 0.4375f + 0.125f * static_cast<float>(redstone::repeaterDelay(state) - 1);
    repeaterLocalToWorld(facing, 0.5f, along, movingX, movingZ);
    addRepeaterTorch(vertices, worldX, y, worldZ, movingX, movingZ, torch);
}}
'''


def main():
    hits = [h for h in Path.cwd().rglob("Chunk.cpp") if h.parent.name == "src" and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts)]
    if len(hits) != 1:
        sys.exit(f"{MARK}: nothing changed. Chunk.cpp: {len(hits)} candidates - run from the project root.")
    p = hits[0]
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        sys.exit(f"{MARK}: already applied, nothing to do.")
    m = list(re.finditer(r"void Chunk::addRedstoneRepeater\(.*?\n\}\n", t, re.S))
    if len(m) != 1:
        sys.exit(f"{MARK}: nothing changed. addRedstoneRepeater found {len(m)} times (expected 1).")
    if "WhiteTint" not in t or "static void addTextureBox(" not in t:
        sys.exit(f"{MARK}: nothing changed. WhiteTint / addTextureBox not found in Chunk.cpp.")
    if t.index("static void addTextureBox(") > m[0].start():
        sys.exit(f"{MARK}: nothing changed. addTextureBox is defined after the repeater function.")
    new = t[:m[0].start()] + NEW + t[m[0].end():]
    print(f"{'would change' if DRY else 'changed'}: {p}")
    if not DRY:
        bk = p.with_name(p.name + ".before_repeater_shape")
        if not bk.exists():
            bk.write_bytes(p.read_bytes())
        p.write_text(new, encoding="utf-8")
        print(f"{MARK}: done. Rebuild with cbuild.")


main()
