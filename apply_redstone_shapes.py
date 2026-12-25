#!/usr/bin/env python3
"""REDSTONE_SHAPES: 3D shapes for the lever, the button and the redstone torch (visual only).

Run from the project root:   python3 apply_redstone_shapes.py [--dry-run]
Only src/world/Chunk.cpp changes (the three addRedstone* functions). Collision and the
selection box do not change. Backup: Chunk.cpp.before_redstone_shapes.
  lever : cobblestone base + a handle that really leans (off = one way, on = the other),
          on a floor, a ceiling or a wall (a wall lever now moves up/down like vanilla)
  button: 6x2x4 pixels, 1 pixel deep when pressed
  torch : thin stick; a wall torch leans away from the wall
"""
import sys
from pathlib import Path

MARK = "REDSTONE_SHAPES"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find_file():
    for c in ("src/world/Chunk.cpp", "src/Chunk.cpp"):
        if Path(c).is_file():
            return Path(c)
    hits = [p for p in Path(".").rglob("Chunk.cpp") if "Nether" not in p.name]
    if len(hits) == 1:
        return hits[0]
    die("Chunk.cpp not found. Run from the project root.")


path = find_file()
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)


def func_span(src, signature):
    start = src.find(signature)
    if start < 0:
        die(f"anchor not found: {signature}")
    brace = src.find("{", start)
    depth = 0
    i = brace
    while i < len(src):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return start, i + 1
        i += 1
    die(f"unbalanced braces after {signature}")


LEVER = r'''void Chunk::addRedstoneLever(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             Block state) {   // REDSTONE_SHAPES
    const bool on = redstone::leverPowered(state);
    const float light = on ? 1.0f : 0.85f;
    using Mount = redstone::LeverMount;
    const Mount mount = redstone::leverMount(state);
    // Local frame: u = along the tilt (0.5 = centre), v = out of the surface it sits on, w = across.
    auto emit = [&](float u0, float v0, float w0, float u1, float v1, float w1, TextureTile tile) {
        float a[3], b[3];
        auto map = [&](float u, float v, float w, float* o) {
            switch (mount) {
            case Mount::FloorX:    o[0] = u;        o[1] = v;        o[2] = w;        break;
            case Mount::FloorZ:    o[0] = w;        o[1] = v;        o[2] = u;        break;
            case Mount::CeilingX:  o[0] = u;        o[1] = 1.0f - v; o[2] = w;        break;
            case Mount::CeilingZ:  o[0] = w;        o[1] = 1.0f - v; o[2] = u;        break;
            case Mount::WallNorth: o[0] = w;        o[1] = u;        o[2] = v;        break;
            case Mount::WallSouth: o[0] = w;        o[1] = u;        o[2] = 1.0f - v; break;
            case Mount::WallWest:  o[0] = v;        o[1] = u;        o[2] = w;        break;
            case Mount::WallEast:  o[0] = 1.0f - v; o[1] = u;        o[2] = w;        break;
            }
        };
        map(u0, v0, w0, a);
        map(u1, v1, w1, b);
        addTextureBox(vertices, worldX, y, worldZ,
                      std::min(a[0], b[0]), std::min(a[1], b[1]), std::min(a[2], b[2]),
                      std::max(a[0], b[0]), std::max(a[1], b[1]), std::max(a[2], b[2]),
                      tile, light);
    };
    // base: 8 x 3 x 6 pixels, cobblestone
    emit(0.25f, 0.0f, 0.3125f, 0.75f, 0.1875f, 0.6875f, TextureTile::Cobblestone);
    // handle: 2 pixels thick, built from thin slices so that it leans (a staircase of boxes)
    constexpr int slices = 8;
    const float lean = on ? 0.30f : -0.30f;
    const float length = 0.42f;
    for (int i = 0; i < slices; ++i) {
        const float t0 = static_cast<float>(i) / slices;
        const float t1 = static_cast<float>(i + 1) / slices;
        const float c = 0.5f + lean * (t0 + t1) * 0.5f;
        const float half = 0.0625f + std::fabs(lean) / slices * 0.5f;   // overlap so no gaps show
        emit(c - half, 0.1875f + length * t0, 0.4375f,
             c + half, 0.1875f + length * t1, 0.5625f, TextureTile::LeverTexture);
    }
}'''

TORCH = r'''void Chunk::addRedstoneTorch(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             Block state) {   // REDSTONE_SHAPES
    const TextureTile tile = redstone::redstoneTorchLit(state)
        ? TextureTile::RedstoneTorchLitTexture : TextureTile::RedstoneTorchOffTexture;
    const auto mount = redstone::redstoneTorchMount(state);
    constexpr float half = 0.0625f;   // 2 pixels wide
    if (mount == redstone::TorchMount::Floor) {
        addTextureBox(vertices, worldX, y, worldZ, 0.5f - half, 0.0f, 0.5f - half,
                      0.5f + half, 0.625f, 0.5f + half, tile, 1.0f);
        return;
    }
    // wall torch: the foot touches the wall, the flame leans away from it
    float dx = 0.0f, dz = 0.0f;   // direction away from the wall
    if (mount == redstone::TorchMount::WallNorth) dz = 1.0f;
    if (mount == redstone::TorchMount::WallSouth) dz = -1.0f;
    if (mount == redstone::TorchMount::WallWest)  dx = 1.0f;
    if (mount == redstone::TorchMount::WallEast)  dx = -1.0f;
    constexpr int slices = 6;
    for (int i = 0; i < slices; ++i) {
        const float t0 = static_cast<float>(i) / slices;
        const float t1 = static_cast<float>(i + 1) / slices;
        const float out = 0.12f + 0.20f * (t0 + t1) * 0.5f;   // distance of the centre from the wall
        const float cx = dx > 0 ? out : dx < 0 ? 1.0f - out : 0.5f;
        const float cz = dz > 0 ? out : dz < 0 ? 1.0f - out : 0.5f;
        const float yy0 = 0.20f + 0.55f * t0;
        const float yy1 = 0.20f + 0.55f * t1;
        addTextureBox(vertices, worldX, y, worldZ, cx - half, yy0, cz - half,
                      cx + half, yy1, cz + half, tile, 1.0f);
    }
}'''

BUTTON = r'''void Chunk::addRedstoneButton(std::vector<float>& vertices, int worldX, int y, int worldZ,
                              Block state) {   // REDSTONE_SHAPES
    const TextureTile tile = textureForBlock(state, 0);
    const bool pressed = redstone::buttonPressed(state);
    const float depth = pressed ? 0.0625f : 0.125f;   // 1 or 2 pixels
    const auto mount = redstone::buttonMount(state);
    using Mount = redstone::LeverMount;
    float x0 = 0.3125f, x1 = 0.6875f;   // 6 pixels
    float y0 = 0.0f,    y1 = depth;
    float z0 = 0.375f,  z1 = 0.625f;    // 4 pixels
    if (mount == Mount::FloorZ || mount == Mount::CeilingZ) {
        x0 = 0.375f;  x1 = 0.625f;
        z0 = 0.3125f; z1 = 0.6875f;
    }
    if (mount == Mount::CeilingX || mount == Mount::CeilingZ) {
        y0 = 1.0f - depth; y1 = 1.0f;
    } else if (mount == Mount::WallNorth) {
        x0 = 0.3125f; x1 = 0.6875f; y0 = 0.375f; y1 = 0.625f; z0 = 0.0f; z1 = depth;
    } else if (mount == Mount::WallSouth) {
        x0 = 0.3125f; x1 = 0.6875f; y0 = 0.375f; y1 = 0.625f; z0 = 1.0f - depth; z1 = 1.0f;
    } else if (mount == Mount::WallWest) {
        z0 = 0.3125f; z1 = 0.6875f; y0 = 0.375f; y1 = 0.625f; x0 = 0.0f; x1 = depth;
    } else if (mount == Mount::WallEast) {
        z0 = 0.3125f; z1 = 0.6875f; y0 = 0.375f; y1 = 0.625f; x0 = 1.0f - depth; x1 = 1.0f;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, y0, z0, x1, y1, z1, tile, 1.0f);
}'''

new = text
for sig, body in (("void Chunk::addRedstoneLever(", LEVER),
                  ("void Chunk::addRedstoneTorch(", TORCH),
                  ("void Chunk::addRedstoneButton(", BUTTON)):
    s, e = func_span(new, sig)
    new = new[:s] + body + new[e:]

# <algorithm> and <cmath> for std::min/max/fabs
need = [h for h in ("<algorithm>", "<cmath>") if f"#include {h}" not in new]
if need:
    i = new.find("#include")
    if i < 0:
        die("no #include found to anchor the headers.")
    new = new[:i] + "".join(f"#include {h}\n" for h in need) + new[i:]

if DRY:
    print(f"{MARK}: would change {path} (lever, torch, button).")
    sys.exit(0)
bk = path.with_name(path.name + ".before_redstone_shapes")
if not bk.exists():
    bk.write_bytes(path.read_bytes())
path.write_text(new, encoding="utf-8")
print(f"{MARK}: done. {path} changed (backup {bk.name}). Now run cbuild.")
