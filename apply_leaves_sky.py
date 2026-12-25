#!/usr/bin/env python3
"""1) Leaves: holes in leaf textures no longer show the sky (white dots); they are
filled with a dark "inside of the tree" colour like Minecraft's dense foliage.
2) Clouds: smaller, more broken-up cloud patches like Minecraft instead of huge blobs.
Run from the project root. Backups: <file>.before_leaves_sky for main.cpp, SkyRenderer.hpp, SkinModel.cpp"""
import shutil

def load(p): return open(p, encoding="utf-8").read()
def backup(p):
    try:
        open(p + ".before_leaves_sky")
    except FileNotFoundError:
        shutil.copyfile(p, p + ".before_leaves_sky")
def sub(text, old, new, what):
    assert old in text, "anchor not found: " + what
    return text.replace(old, new, 1)

# ------------------------------------------------------------------ main.cpp
path = "src/main.cpp"
text = load(path)
if "LEAF_HOLES" not in text:
    backup(path)
    text = sub(text, "uniform vec4 acaciaFoliageUvBounds;\n",
               "uniform vec4 acaciaFoliageUvBounds;\n"
               "uniform vec4 spruceFoliageUvBounds;\n"
               "uniform vec4 birchFoliageUvBounds;\n"
               "uniform vec4 cherryFoliageUvBounds;\n", "uniform declarations")
    text = sub(text, "    if (texel.a < 0.5) discard;\n",
"""    // LEAF_HOLES: neighbouring leaf blocks hide their shared faces, so the holes in a
    // leaf texture would show straight through the whole tree to the sky (white dots).
    // Fill them with a dark "inside of the foliage" colour instead.
    if (texel.a < 0.5) {
        bool cherry = insideBounds(cherryFoliageUvBounds);
        bool leaf = cherry || insideBounds(foliageUvBounds)
            || insideBounds(jungleFoliageUvBounds) || insideBounds(acaciaFoliageUvBounds)
            || insideBounds(spruceFoliageUvBounds) || insideBounds(birchFoliageUvBounds);
        if (!leaf) discard;
        texel = cherry ? vec4(0.62, 0.36, 0.48, 1.0) : vec4(0.30, 0.30, 0.30, 1.0);
    }
""", "alpha discard")
    text = sub(text,
        '    setFoliageUvBounds("acaciaFoliageUvBounds", TextureTile::AcaciaLeaves);\n',
        '    setFoliageUvBounds("acaciaFoliageUvBounds", TextureTile::AcaciaLeaves);\n'
        '    setFoliageUvBounds("spruceFoliageUvBounds", TextureTile::SpruceLeaves);\n'
        '    setFoliageUvBounds("birchFoliageUvBounds", TextureTile::BirchLeaves);\n'
        '    setFoliageUvBounds("cherryFoliageUvBounds", TextureTile::CherryLeaves);\n',
        "uniform setup")
    open(path, "w", encoding="utf-8").write(text)
    print("patched", path)
else:
    print("main.cpp already patched")

# ------------------------------------------------------------------ SkyRenderer.hpp
path = "src/SkyRenderer.hpp"
text = load(path)
old = ("        float n = 0.65 * valueNoise(cell / 7.0) + 0.35 * valueNoise(cell / 2.5 + 31.7);\n"
       "        float cover = step(0.54, n);\n")
new = ("        float n = 0.55 * valueNoise(cell / 3.5) + 0.45 * valueNoise(cell / 1.6 + 31.7);\n"
       "        float cover = step(0.57, n);\n")
if old in text:
    backup(path)
    open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    print("patched", path)
else:
    print("SkyRenderer.hpp: cloud lines not found or already patched")

# ------------------------------------------------------------------ SkinModel.cpp
# Mobs share the world shader: switch the new leaf bounds off for them (like the
# existing oak/jungle/acacia ones), otherwise their transparent pixels would be filled.
path = "src/entities/render/SkinModel.cpp"
text = load(path)
if "spruceFoliageLocation" not in text:
    backup(path)
    text = sub(text,
        "    const GLint acaciaFoliageLocation =\n        glGetUniformLocation(shaderProgram, \"acaciaFoliageUvBounds\");\n",
        "    const GLint acaciaFoliageLocation =\n        glGetUniformLocation(shaderProgram, \"acaciaFoliageUvBounds\");\n"
        "    const GLint spruceFoliageLocation =\n        glGetUniformLocation(shaderProgram, \"spruceFoliageUvBounds\");\n"
        "    const GLint birchFoliageLocation =\n        glGetUniformLocation(shaderProgram, \"birchFoliageUvBounds\");\n"
        "    const GLint cherryFoliageLocation =\n        glGetUniformLocation(shaderProgram, \"cherryFoliageUvBounds\");\n",
        "SkinModel locations")
    text = sub(text, "    GLfloat savedAcaciaFoliage[4]{};\n",
        "    GLfloat savedAcaciaFoliage[4]{};\n    GLfloat savedSpruceFoliage[4]{};\n"
        "    GLfloat savedBirchFoliage[4]{};\n    GLfloat savedCherryFoliage[4]{};\n", "saved arrays")
    text = sub(text, "    glGetUniformfv(shaderProgram, acaciaFoliageLocation, savedAcaciaFoliage);\n",
        "    glGetUniformfv(shaderProgram, acaciaFoliageLocation, savedAcaciaFoliage);\n"
        "    glGetUniformfv(shaderProgram, spruceFoliageLocation, savedSpruceFoliage);\n"
        "    glGetUniformfv(shaderProgram, birchFoliageLocation, savedBirchFoliage);\n"
        "    glGetUniformfv(shaderProgram, cherryFoliageLocation, savedCherryFoliage);\n", "save uniforms")
    text = sub(text, "    glUniform4f(acaciaFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);\n",
        "    glUniform4f(acaciaFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);\n"
        "    glUniform4f(spruceFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);\n"
        "    glUniform4f(birchFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);\n"
        "    glUniform4f(cherryFoliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);\n", "disable uniforms")
    text = sub(text, "    glUniform4fv(acaciaFoliageLocation, 1, savedAcaciaFoliage);\n",
        "    glUniform4fv(acaciaFoliageLocation, 1, savedAcaciaFoliage);\n"
        "    glUniform4fv(spruceFoliageLocation, 1, savedSpruceFoliage);\n"
        "    glUniform4fv(birchFoliageLocation, 1, savedBirchFoliage);\n"
        "    glUniform4fv(cherryFoliageLocation, 1, savedCherryFoliage);\n", "restore uniforms")
    open(path, "w", encoding="utf-8").write(text)
    print("patched", path)
print("OK")
