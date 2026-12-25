#!/usr/bin/env python3
"""REDSTONE_PISTON_SHAPE: real piston shapes (like Minecraft) instead of full cubes for the extended parts.
 * Piston head (the cell in front of an extended piston): a 4/16 thick plate at the far end (front texture =
   piston_top / sticky top, edges = piston_side) and a 4x4 rod behind it.
 * Extended piston body: only 12/16 deep (back = piston_bottom, front = piston_inner) with the rod continuing
   through the 4/16 gap in front of it. Works in all 6 directions; the side texture is rotated along the piston.
 * Chunk.hpp: new addPiston declaration (next to addHopper); head and extended body no longer hide the faces
   of their neighbours, no longer count as full light blockers; mesher branch before the hopper branch.
 * Chunk.cpp: addPistonBox helper + Chunk::addPiston (placed before addComposter).
Collision/selection stay a full cube. Needs apply_piston_render.py (tiles). Rebuild with cbuild.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_PISTON_SHAPE).
Backups: Chunk.hpp.before_piston_shape, Chunk.cpp.before_piston_shape"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_SHAPE"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    hits = [h for h in Path.cwd().rglob(name) if h.parent.name == "src" and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts)]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


PARTIAL_OTHER = ("|| redstone::isPistonHead(other)\n"
                 "                    || (redstone::isPiston(other) && redstone::pistonExtended(other))")


def t_hpp(t):
    if "PistonStateLast" not in t or "PistonSideTexture" not in t:
        raise ValueError("pistons are not in Chunk.hpp (apply_piston_core.py / apply_piston_render.py first)")
    t = rep(t, "            && !redstone::isHopper(block)   // HOPPER_BLOCK\n",
            "            && !redstone::isHopper(block)   // HOPPER_BLOCK\n"
            f"            && !redstone::isPistonHead(block)   // {MARK}\n"
            "            && !(redstone::isPiston(block) && redstone::pistonExtended(block))\n",
            "occludesAmbientLight")
    t = rep(t, "                    || redstone::isHopper(other)   // HOPPER_BLOCK\n",
            "                    || redstone::isHopper(other)   // HOPPER_BLOCK\n"
            f"                    {PARTIAL_OTHER}   // {MARK}\n", "hidesFaces")
    t = rep(t, "                            || redstone::isHopper(neighbor)   // HOPPER_BLOCK\n",
            "                            || redstone::isHopper(neighbor)   // HOPPER_BLOCK\n"
            f"                            || redstone::isPistonHead(neighbor)   // {MARK}\n"
            "                            || (redstone::isPiston(neighbor) && redstone::pistonExtended(neighbor))\n",
            "neighbour list")
    t = rep(t, "                    if (redstone::isHopper(block)) {   // HOPPER_BLOCK\n",
            f"                    if (redstone::isPistonHead(block)   // {MARK}\n"
            "                        || (redstone::isPiston(block) && redstone::pistonExtended(block))) {\n"
            "                        addPiston(vertices, worldX, y, worldZ, block,\n"
            "                                  blockFaceLight(BlockFace::Top,\n"
            "                                      columnSkyLight[static_cast<std::size_t>(y)]));\n"
            "                        continue;\n"
            "                    }\n\n"
            "                    if (redstone::isHopper(block)) {   // HOPPER_BLOCK\n", "mesher branch")
    t = rep(t, "    static void addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
               "                          int facing, float light);\n",
            "    static void addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
            "                          int facing, float light);\n"
            f"    // {MARK}: piston head (plate + rod) and extended piston body (12/16 deep + rod).\n"
            "    static void addPiston(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
            "                          Block block, float light);\n", "declaration")
    return t


IMPL = f'''// {MARK}: a box in the piston's own frame. a, b = the two sideways axes, t = along the piston
// (0 = back, 1 = front, the side the head comes out of). tiles: 0 -a, 1 +a, 2 -b, 3 +b, 4 back, 5 front.
// The texture of a side face runs along the piston (its top = the front), like the vanilla model.
static void addPistonBox(std::vector<float>& vertices, int worldX, int y, int worldZ, int facing,
                         float a0, float b0, float t0, float a1, float b1, float t1,
                         const TextureTile tiles[6], float light) {{
    const auto toWorld = [facing](float a, float b, float t, float out[3]) {{
        switch (facing) {{
        case 0: out[0] = a;        out[1] = 1.0f - t; out[2] = b;        break;   // down
        case 1: out[0] = a;        out[1] = t;        out[2] = b;        break;   // up
        case 2: out[0] = a;        out[1] = b;        out[2] = 1.0f - t; break;   // north (-z)
        case 3: out[0] = a;        out[1] = b;        out[2] = t;        break;   // south (+z)
        case 4: out[0] = 1.0f - t; out[1] = b;        out[2] = a;        break;   // west (-x)
        default: out[0] = t;       out[1] = b;        out[2] = a;        break;   // east (+x)
        }}
    }};
    constexpr int order[6] = {{0, 1, 2, 2, 3, 0}};
    const float lo[3] = {{a0, b0, t0}};
    const float hi[3] = {{a1, b1, t1}};
    for (int face = 0; face < 6; ++face) {{
        const int axis = face / 2;
        const int side = face % 2;
        const int uAxis = axis == 0 ? 1 : 0;
        const int vAxis = axis == 2 ? 1 : 2;
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tiles[face]));
        float corner[4][5];   // world x, y, z, tu, tv
        const int uSel[4] = {{0, 1, 1, 0}};
        const int vSel[4] = {{0, 0, 1, 1}};
        for (int k = 0; k < 4; ++k) {{
            float local[3];
            local[axis] = side ? hi[axis] : lo[axis];
            local[uAxis] = uSel[k] ? hi[uAxis] : lo[uAxis];
            local[vAxis] = vSel[k] ? hi[vAxis] : lo[vAxis];
            float w[3];
            toWorld(local[0], local[1], local[2], w);
            corner[k][0] = w[0]; corner[k][1] = w[1]; corner[k][2] = w[2];
            corner[k][3] = local[uAxis];
            corner[k][4] = local[vAxis];
        }}
        // The engine expects (p1 - p0) x (p3 - p0) to point INTO the block; flip when it does not.
        float origin[3], normal[3];
        toWorld(0.0f, 0.0f, 0.0f, origin);
        float unit[3] = {{0.0f, 0.0f, 0.0f}};
        unit[axis] = side ? 1.0f : -1.0f;
        toWorld(unit[0], unit[1], unit[2], normal);
        for (int i = 0; i < 3; ++i) normal[i] -= origin[i];
        const float e1[3] = {{corner[1][0] - corner[0][0], corner[1][1] - corner[0][1], corner[1][2] - corner[0][2]}};
        const float e3[3] = {{corner[3][0] - corner[0][0], corner[3][1] - corner[0][1], corner[3][2] - corner[0][2]}};
        const float cross[3] = {{e1[1] * e3[2] - e1[2] * e3[1], e1[2] * e3[0] - e1[0] * e3[2],
                                e1[0] * e3[1] - e1[1] * e3[0]}};
        if (cross[0] * normal[0] + cross[1] * normal[1] + cross[2] * normal[2] > 0.0f) {{
            for (int i = 0; i < 5; ++i) std::swap(corner[1][i], corner[3][i]);
        }}
        for (int k : order) {{
            vertices.insert(vertices.end(), {{
                static_cast<float>(worldX) + corner[k][0],
                static_cast<float>(y) + corner[k][1],
                static_cast<float>(worldZ) + corner[k][2],
                uv.u0 + (uv.u1 - uv.u0) * corner[k][3],
                uv.vBottom + (uv.vTop - uv.vBottom) * corner[k][4],
                light,
                WhiteTint[k][0], WhiteTint[k][1], WhiteTint[k][2], WhiteTint[k][3]
            }});
        }}
    }}
}}

void Chunk::addPiston(std::vector<float>& vertices, int worldX, int y, int worldZ,
                      Block block, float light) {{
    constexpr float p = 1.0f / 16.0f;
    const int facing = redstone::pistonFacing(block);
    const TextureTile side = TextureTile::PistonSideTexture;
    if (redstone::isPistonHead(block)) {{
        const TextureTile front = redstone::pistonSticky(block) ? TextureTile::PistonTopStickyTexture
                                                                : TextureTile::PistonTopTexture;
        const TextureTile plate[6] = {{side, side, side, side, side, front}};
        addPistonBox(vertices, worldX, y, worldZ, facing, 0.0f, 0.0f, 12 * p, 1.0f, 1.0f, 1.0f,
                     plate, light);
        const TextureTile rod[6] = {{side, side, side, side, side, side}};
        addPistonBox(vertices, worldX, y, worldZ, facing, 6 * p, 6 * p, 0.0f, 10 * p, 10 * p, 12 * p,
                     rod, light);
        return;
    }}
    const TextureTile body[6] = {{side, side, side, side, TextureTile::PistonBottomTexture,
                                  TextureTile::PistonInnerTexture}};
    addPistonBox(vertices, worldX, y, worldZ, facing, 0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 12 * p, body, light);
    const TextureTile rod[6] = {{side, side, side, side, side, side}};
    addPistonBox(vertices, worldX, y, worldZ, facing, 6 * p, 6 * p, 12 * p, 10 * p, 10 * p, 1.0f,
                 rod, light);
}}

'''


def t_cpp(t):
    return rep(t, "void Chunk::addComposter(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
                  "                         int level, float light) {\n",
               IMPL + "void Chunk::addComposter(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
                      "                         int level, float light) {\n", "addComposter anchor")


def main():
    hpp, cpp = locate("Chunk.hpp"), locate("Chunk.cpp")
    plan = [(hpp, t_hpp), (cpp, t_cpp)]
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
        die("Partly applied already - restore the *.before_piston_shape files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_shape")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
