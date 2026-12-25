#!/usr/bin/env python3
"""Clouds shaped by Minecraft's clouds.png (256x256, one pixel = one 12-block cell), moving at
Minecraft's speed (0.6 blocks/s) and as see-through as Minecraft's cloud colour (#ccffffff).

First put the picture at  assets/textures/environment/clouds.png
Run from the project root:  python3 apply_cloud_map.py          (apply)
                            python3 apply_cloud_map.py --undo   (restore)
Without the picture the game falls back to the old noise clouds.
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("SkyRenderer.hpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/SkyRenderer.hpp not found).")
path = found[0]
backup = Path(str(path) + ".before_cloud_map")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

if not Path("assets/textures/environment/clouds.png").is_file():
    sys.exit("Put clouds.png in assets/textures/environment/ first.")
text = path.read_text(encoding="utf-8")
if "CLOUD_MAP" in text:
    sys.exit("Already applied.")

EDITS = [
    ('#include "Math.hpp"\n', '#include "Math.hpp"\n#include "TextureAtlas.hpp" // CLOUD_MAP: loadPngRgba\n'),
    ("        glGenVertexArrays(1, &vao);\n        return vao != 0;\n",
     "        glGenVertexArrays(1, &vao);\n        loadCloudMap(); // CLOUD_MAP\n        return vao != 0;\n"),
    ("        vao = 0;\n        program = 0;\n    }\n",
     "        vao = 0;\n        program = 0;\n"
     "        if (cloudTexture != 0)\n            glDeleteTextures(1, &cloudTexture); // CLOUD_MAP\n"
     "        cloudTexture = 0;\n    }\n"),
    ("        glBindVertexArray(vao);\n        glDrawArrays(GL_TRIANGLES, 0, 3);\n",
     "        // CLOUD_MAP: the cloud picture goes on its own texture unit\n"
     "        GLint previousActiveTexture = 0;\n"
     "        GLint previousCloudTexture = 0;\n"
     "        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);\n"
     "        glActiveTexture(GL_TEXTURE0 + CloudUnit);\n"
     "        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousCloudTexture);\n"
     "        glBindTexture(GL_TEXTURE_2D, cloudTexture);\n"
     "        glUniform1i(uniform(\"cloudMap\"), CloudUnit);\n"
     "        glUniform1i(uniform(\"useCloudMap\"), cloudTexture != 0 ? 1 : 0);\n"
     "        glBindVertexArray(vao);\n        glDrawArrays(GL_TRIANGLES, 0, 3);\n"
     "        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousCloudTexture));\n"
     "        glActiveTexture(static_cast<GLenum>(previousActiveTexture));\n"),
    ("  private:\n    GLuint program{0};\n    GLuint vao{0};\n",
     """  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint cloudTexture{0}; // CLOUD_MAP
    static constexpr int CloudUnit = 5;

    // CLOUD_MAP: one pixel of clouds.png is one cloud cell; transparent pixels are empty.
    void loadCloudMap() {
        LoadedImage image;
        bool loaded = false;
        for (const char* candidate : {"assets/textures/environment/clouds.png",
                                      "../assets/textures/environment/clouds.png"}) {
            if (loadPngRgba(candidate, image)) {
                loaded = true;
                break;
            }
        }
        if (!loaded || image.width <= 0 || image.height <= 0 ||
            image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4) {
            std::cerr << "clouds.png not found: using the noise clouds\\n";
            return;
        }
        GLint previousTexture = 0;
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGenTextures(1, &cloudTexture);
        glBindTexture(GL_TEXTURE_2D, cloudTexture);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, image.width, image.height, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, image.rgba.data());
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    }
"""),
    ("uniform float cloudThickness;\n",
     "uniform float cloudThickness;\nuniform sampler2D cloudMap; // CLOUD_MAP\nuniform int useCloudMap;\n"),
    ("float cloudAt(vec2 cell) {\n    float n = 0.55",
     "float cloudAt(vec2 cell) {\n"
     "    if (useCloudMap != 0) { // CLOUD_MAP: a pixel of clouds.png is a cell\n"
     "        ivec2 size = textureSize(cloudMap, 0);\n"
     "        ivec2 texel = ivec2(mod(cell, vec2(size)));\n"
     "        return texelFetch(cloudMap, texel, 0).a > 0.04 ? 1.0 : 0.0;\n"
     "    }\n"
     "    float n = 0.55"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:50]!r}). Nothing was changed.")
    text = text.replace(old, new)
# Minecraft's speed and cloud opacity (also fine if the sed from the last message was applied)
text = text.replace("vec2(time * 1.6, 0.0)", "vec2(time * 0.6, 0.0)")
text = text.replace("fade * 0.92)", "fade * 0.80)")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
