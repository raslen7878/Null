#!/usr/bin/env python3
"""REDSTONE_TRIDENT_3P: the player's held trident is drawn with the real 3D trident model in the
2nd / 3rd person views (F5 back and front), like the first-person one.
Edits src/DroppedItems.cpp only.  Run from the project root.
Options: --twist DEG (turn around the shaft, default 60) --tilt DEG (default 0)
         --grip PX (how far the hand is from the model origin along the shaft, default 10)
         --scale S (default 1.0) --dry-run
Re-running with other options retunes the pose (the old values are replaced)."""
import argparse, pathlib, re, sys

MARK = "REDSTONE_TRIDENT_3P"
ap = argparse.ArgumentParser()
ap.add_argument("--twist", type=float, default=60.0)
ap.add_argument("--tilt", type=float, default=0.0)
ap.add_argument("--grip", type=float, default=10.0)
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

p = pathlib.Path("src/DroppedItems.cpp")
if not p.exists():
    print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
t = p.read_text(encoding="utf-8")

POSE = (f"    constexpr float TridentTwist = {a.twist:.3f}f, TridentTilt = {a.tilt:.3f}f, "
        f"TridentGrip = {a.grip:.3f}f, TridentScale = {a.scale:.3f}f; // {MARK}_POSE\n")
pose_re = re.compile(r"^[ \t]*constexpr float TridentTwist = .*// " + MARK + r"_POSE\n", re.M)

if MARK + "_HELPER" in t:
    if not pose_re.search(t):
        print(f"{MARK}: nothing changed. pose line missing."); sys.exit(1)
    t2 = pose_re.sub(lambda m: POSE, t)
    if a.dry_run:
        print(f"{MARK}: dry-run OK (retune)."); sys.exit(0)
    p.write_text(t2, encoding="utf-8")
    print(f"{MARK}: pose updated. Next: cbuild"); sys.exit(0)

HELPER = f'''// {MARK}_HELPER: the vanilla trident (TridentModel.java, texture 32 x 32) drawn in the avatar's hand.
namespace {{
struct HeldTridentMesh {{
    GLuint vao = 0;
    GLuint vbo = 0;
    GLuint texture = 0;
    GLsizei count = 0;
    bool tried = false;
}};
HeldTridentMesh g_heldTrident;

bool buildHeldTrident() {{
    HeldTridentMesh& mesh = g_heldTrident;
    if (mesh.tried)
        return mesh.vao != 0;
    mesh.tried = true;
    LoadedImage image;
    if (!loadPngRgba("assets/textures/entity/trident/trident.png", image) || image.width != 32 ||
        image.height != 32) {{
        std::cerr << "Could not load the held trident skin\\n";
        return false;
    }}
    while (glGetError() != GL_NO_ERROR) {{
    }} // drop stale errors so createTexture does not take them for its own
    mesh.texture = createTexture(image);
    if (mesh.texture == 0)
        return false;
    struct Part {{ float mn[3]; float mx[3]; float u; float v; }};
    // y-up: the prongs point to +Y, the shaft hangs below the origin (same boxes as the thrown one).
    const Part parts[5] = {{{{{{-0.5f, -27.0f, -0.5f}}, {{0.5f, -2.0f, 0.5f}}, 0.0f, 6.0f}},
                           {{{{-1.5f, -2.0f, -0.5f}}, {{1.5f, 0.0f, 0.5f}}, 4.0f, 0.0f}},
                           {{{{-2.5f, -1.0f, -0.5f}}, {{-1.5f, 3.0f, 0.5f}}, 4.0f, 3.0f}},
                           {{{{-0.5f, 0.0f, -0.5f}}, {{0.5f, 4.0f, 0.5f}}, 0.0f, 0.0f}},
                           {{{{1.5f, -1.0f, -0.5f}}, {{2.5f, 3.0f, 0.5f}}, 4.0f, 3.0f}}}};
    constexpr int order[6] = {{0, 1, 2, 2, 3, 0}};
    constexpr float uvCorners[4][2] = {{{{0.0f, 0.0f}}, {{0.0f, 1.0f}}, {{1.0f, 1.0f}}, {{1.0f, 0.0f}}}};
    std::vector<float> data;
    for (const Part& part : parts) {{
        const float w = part.mx[0] - part.mn[0], h = part.mx[1] - part.mn[1], d = part.mx[2] - part.mn[2];
        const float u = part.u, v = part.v;
        // -x, +x, +y, -y, -z, +z (x, y, width, height) in the 32 px layout
        const float regions[6][4] = {{{{u, v + d, d, h}}, {{u + d + w, v + d, d, h}}, {{u + d, v, w, d}},
                                      {{u + d + w, v, w, d}}, {{u + 2.0f * d + w, v + d, w, h}},
                                      {{u + d, v + d, w, h}}}};
        for (int face = 0; face < 6; ++face) {{
            const float u0 = regions[face][0] / 32.0f;
            const float u1 = (regions[face][0] + regions[face][2]) / 32.0f;
            const float vTop = regions[face][1] / 32.0f;
            const float vBottom = (regions[face][1] + regions[face][3]) / 32.0f;
            float corner[4][3];
            for (int index = 0; index < 4; ++index)
                for (int axis = 0; axis < 3; ++axis)
                    corner[index][axis] = (Chunk::FaceCornerOffsets[face][index][axis] > 0.5f
                                               ? part.mx[axis]
                                               : part.mn[axis]) / 16.0f;
            for (int index : order) {{
                data.insert(data.end(), {{corner[index][0], corner[index][1], corner[index][2],
                                         uvCorners[index][0] == 0.0f ? u0 : u1,
                                         uvCorners[index][1] == 0.0f ? vBottom : vTop,
                                         1.0f, 1.0f, 1.0f, 1.0f, 0.0f}});
            }}
        }}
    }}
    mesh.count = static_cast<GLsizei>(data.size() / 10);
    glGenVertexArrays(1, &mesh.vao);
    glGenBuffers(1, &mesh.vbo);
    glBindVertexArray(mesh.vao);
    glBindBuffer(GL_ARRAY_BUFFER, mesh.vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(data.size() * sizeof(float)), data.data(),
                 GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 10 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(4);
    glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(6 * sizeof(float)));
    glEnableVertexAttribArray(5);
    glBindVertexArray(0);
    return true;
}}
}} // namespace

'''

BRANCH = f'''    if (item.craftItem == CraftItem::Trident && buildHeldTrident()) {{ // {MARK}
{POSE}        Mat4 tridentScale = Mat4::identity();
        tridentScale.value[0] = TridentScale;
        tridentScale.value[5] = TridentScale;
        tridentScale.value[10] = TridentScale;
        Mat4 tridentToArm{{}};
        tridentToArm.value = {{-1.0f,          0.0f,           0.0f,         0.0f,
                              0.0f,           0.0f,           1.0f,         0.0f,
                              0.0f,           1.0f,           0.0f,         0.0f,
                              -1.0f / 16.0f, -10.0f / 16.0f,  2.0f / 16.0f, 1.0f}};
        const Mat4 tridentModel =
            armModel * tridentToArm * rotationXMatrix(TridentTilt) *
            Mat4::translationYaw(Vec3{{0.0f, 0.0f, 0.0f}}, TridentTwist) * tridentScale *
            translationMatrix(Vec3{{0.0f, TridentGrip / 16.0f, 0.0f}});
        glUseProgram(program);
        const GLint foliageLoc = glGetUniformLocation(program, "foliageUvBounds");
        const GLint jungleLoc = glGetUniformLocation(program, "jungleFoliageUvBounds");
        const GLint acaciaLoc = glGetUniformLocation(program, "acaciaFoliageUvBounds");
        GLfloat savedF[4]{{}}, savedJ[4]{{}}, savedA[4]{{}};
        glGetUniformfv(program, foliageLoc, savedF);
        glGetUniformfv(program, jungleLoc, savedJ);
        glGetUniformfv(program, acaciaLoc, savedA);
        glUniform4f(foliageLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniform4f(jungleLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniform4f(acaciaLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
        glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
        glVertexAttrib1f(4, 1.0f);
        glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, g_heldTrident.texture);
        glBindVertexArray(g_heldTrident.vao);
        glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                           tridentModel.value.data());
        glDrawArrays(GL_TRIANGLES, 0, g_heldTrident.count);
        glBindVertexArray(0);
        glUniform4fv(foliageLoc, 1, savedF);
        glUniform4fv(jungleLoc, 1, savedJ);
        glUniform4fv(acaciaLoc, 1, savedA);
        return;
    }}
'''

m1 = list(re.finditer(r"^void DroppedItems::drawHeld\(", t, re.M))
m2 = list(re.finditer(r"^[ \t]*if \(item\.craftItem == CraftItem::Shield\)\n[ \t]*return;[^\n]*\n", t, re.M))
if len(m1) != 1 or len(m2) != 1:
    print(f"{MARK}: nothing changed. anchors: drawHeld={len(m1)} shield-return={len(m2)} (expected 1 and 1)."); sys.exit(1)
if "CraftItem::Trident" not in t and "Trident" not in pathlib.Path("src/CraftItem.hpp").read_text(encoding="utf-8", errors="ignore") if pathlib.Path("src/CraftItem.hpp").exists() else False:
    print(f"{MARK}: nothing changed. apply_trident_item.py must be applied first."); sys.exit(1)
out = t[:m2[0].start()] + BRANCH + t[m2[0].start():]
out = out[:m1[0].start()] + HELPER + out[m1[0].start():]
if a.dry_run:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
bak = p.parent / (p.name + ".before_trident3p")
if not bak.exists():
    bak.write_text(t, encoding="utf-8")
p.write_text(out, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
